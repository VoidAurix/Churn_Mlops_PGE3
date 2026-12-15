# Lab 3.4 – Load test, deploy, update, autoscale

## Setup / Before you start
Copied `lab3/lab-3.3` to `lab3/lab-3.4` (with `.git`, `mlflow.db`, `models/champion/`; without `.venv` and `models/release/`), then `uv sync --extra train`.
Branch `main`, starting commit `dbb172e` (end of Lab 3.3).
```
docker images churn-api                      → churn-api:local, churn-api:v2 (Lab 3.2)
kind version                                 → kind v0.33.0 go1.26.7 windows/amd64
kubectl version --client                     → Client Version: v1.36.1, Kustomize Version: v5.8.1
uvx locust --version                         → locust 2.48.0
```
kind was missing at first; installed with `winget install --id Kubernetes.kind -e` (the winget shim folder is not on the PATH of an already-open shell, so I prepended `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Kubernetes.kind_*` to `$env:Path`).

Machine: Windows 11, 16 logical CPUs on the host, but the **Docker Desktop VM has 4 CPUs and ~7 GB**. Both the container of Step 1 and the whole kind cluster of Steps 2–5 run in that VM. Shell: Windows PowerShell 5.1.

## Step 1 – Load test one container (core)
`loadtest/locustfile.py` = the page's code (ruff-format added the PEP 8 blank lines). Target: the **production image** (`make docker-build && make docker-run` → `churn-api:local`, champion v2), not `make serve --reload`, as the "Test what you ship" tip says.
```
uvx locust -f loadtest/locustfile.py --host http://localhost:8000 `
    --headless --users 30 --spawn-rate 10 --run-time 1m --only-summary
```
My output:
```
Type     Name        # reqs   # fails |  Avg   Min   Max   Med |  req/s
GET      /health        440   0(0.00%)|   41     2   189    35 |   7.42
POST     /predict      4117   0(0.00%)|   81    11   351    76 |  69.46
         Aggregated    4557   0(0.00%)|   77     2   351    72 |  76.89
Type     Name           50%   66%   75%   80%   90%   95%   98%   99%  100%
POST     /predict        76    95   110   120   140   160   190   220   350
```
**Difference with the page** (83.57 + 8.02 = 91.6 req/s, p95 53 ms): my latencies are ~4× higher (median 76 ms vs 16 ms) and so throughput is lower (76.9 req/s). Reasons: the container runs inside the 4-CPU Docker Desktop VM (WSL2) and every request crosses the Windows → WSL2 port proxy, while the page measured on a 16-core Linux laptop; Locust itself shares the host. Still **0 failures** and p95 = 160 ms < the 300 ms objective.

**Little's law check:** N = 30, Z = 0.3 s, R ≈ 0.077 s → 30 / 0.377 = 79.6 req/s predicted, 76.9 measured. At 30 users the users (think time) still dominate, but my R is no longer negligible as it is on the page.

`git commit -m "Add a Locust load test of the prediction API"` → `47dcced`.

### Exercise – find the knee (20 s per level, same container)
`uvx locust ... --headless --users N --spawn-rate 20 --run-time 20s --csv sweep/uN`, no failures at any level:

| Users | Requests/s | p50 (ms) | p95 (ms) | p99 (ms) | avg (ms) |
|---:|---:|---:|---:|---:|---:|
| 10 | 27.2 | 58 | 80 | 300 | 60 |
| 20 | 54.6 | 65 | 110 | 230 | 64 |
| 40 | 88.3 | 140 | 310 | 480 | 149 |
| 50 | 90.2 | 240 | 420 | 560 | 253 |
| 80 | 88.9 | 590 | 810 | 980 | 591 |
| 100 | 88.5 | 800 | 1000 | 1400 | 813 |
| 160 | 87.7 | 1500 | 2000 | 2100 | 1483 |
| 200 | 86.7 | 2000 | 2400 | 2600 | 1931 |

- **At which point does the rate stop growing?** Around **40 users / ~88–90 req/s** (page: 40 users / ~103–107 req/s). From 40 to 200 users the throughput is flat (even slightly decreasing: more queueing overhead).
- **What happens to the latency, and why?** Past the knee every extra user only adds waiting time: p50 goes 140 → 2000 ms and p95 310 → 2400 ms while req/s does not move. The container is CPU-bound on **one core**: `docker stats` at 80 users showed `105.19%` CPU (one core plus a little I/O) and 174.4 MiB, while Locust's own python process used ~28% of a host core, so the load generator is not the bottleneck. One uvicorn process runs the Python code on one core (GIL); requests queue in front of it.
- **Little's law at saturation:** 200 users, 86.7 req/s → R = 200 / 86.7 − 0.3 = 2.0 s, matches the measured average 1.93 s.
- **Capacity of one container on this machine: ~88 req/s (~900 customers/s with batches of 1–20), keep it below ~40 concurrent users for p95 < 300 ms.** Scaling = more processes or more replicas (Steps 3–5).

## Step 2 – A local cluster (advanced)
```
kind create cluster --name churn
 ✓ Ensuring node image (kindest/node:v1.37.0)  ... ✓ Installing StorageClass
Set kubectl context to "kind-churn"
kubectl get nodes
NAME                  STATUS     ROLES           AGE   VERSION
churn-control-plane   NotReady   control-plane   9s    v1.37.0
kubectl wait --for=condition=Ready node --all → node/churn-control-plane condition met
NAME                  STATUS   ROLES           AGE   VERSION
churn-control-plane   Ready    control-plane   22s   v1.37.0
```
As expected: NotReady first, then Ready. Version 1.37.0 instead of 1.27.3 (kind 0.33 ships a newer node image).

## Step 3 – Load the image and deploy (advanced)
`k8s/deployment.yaml`, `k8s/service.yaml`, `k8s/hpa.yaml`, `k8s/kustomization.yaml` = the page's manifests (one addition in Step 4, see below).
```
uv run python -m churn.registry export --alias champion --out models/champion
  exported churn-classifier v2 (@champion) to models\champion
docker build --build-arg MODEL_DIR=models/champion -t churn-api:local .
kind load docker-image churn-api:local --name churn
  Image: "churn-api:local" with ID "sha256:eb68ee4f..." not yet present on node "churn-control-plane", loading...
kubectl apply -k k8s/
  service/churn-api created
  deployment.apps/churn-api created
  horizontalpodautoscaler.autoscaling/churn-api created
kubectl rollout status deployment/churn-api
  deployment "churn-api" successfully rolled out
kubectl get pods -o wide
NAME                         READY   STATUS    RESTARTS   AGE   IP           NODE
churn-api-5488698f58-4rvz8   1/1     Running   0          7s    10.244.0.6   churn-control-plane
churn-api-5488698f58-pvv66   1/1     Running   0          7s    10.244.0.5   churn-control-plane
kubectl port-forward service/churn-api 8081:80   (second terminal)
curl.exe -s localhost:8081/model
{"version":2,"model_name":"churn-classifier","alias":"champion","run_id":"744563d55d1843988221f8fe69a8bb25",...}
```
Matches the page: two pods 1/1 Running, `{"version":2,...}`. Pod name = Deployment `churn-api` + template hash `5488698f58` + random suffix.

## Step 4 – A rolling update under load, then a rollback (advanced)
`loadtest/incluster.py` and `k8s/loadtest-pod.yaml` = the page's code.
```
docker build --build-arg MODEL_DIR=models -t churn-api:v3 .      # models/ = last dvc repro, run 744563d5...
kind load docker-image churn-api:v3 --name churn
kubectl create configmap load --from-file=loadtest/incluster.py    → configmap/load created
kubectl apply -f k8s/loadtest-pod.yaml                             → pod/loadtest created
Start-Sleep 10
kubectl set image deployment/churn-api api=churn-api:v3            → image updated
kubectl rollout status deployment/churn-api --timeout=180s         → successfully rolled out
kubectl rollout history deployment/churn-api
REVISION  CHANGE-CAUSE
1         <none>
2         <none>
```
Note: in my project the "new version" (models/ from the last `dvc repro`) comes from the **same MLflow run** as the champion (`744563d5...`: Lab 3.3 only changed the decision threshold, which does not retrain). The API reports it by run id, so the two versions are still distinguishable (`'2'` vs `'744563d5...'`), which is all the test needs.

### First run: a real mismatch
```
kubectl logs loadtest
requests ok=28155 failed=107 by model version={'2': 2154, '744563d55d1843988221f8fe69a8bb25': 26001}
```
**107 failed requests (0.38%)**, the page expects `failed=0`. Diagnosis: I ran a copy of `incluster.py` (scratch only, not committed) that also records the exception type and the time of each failure, during the rollback `v3 → local` (120 s, 12 threads):
```
requests ok=5034 failed=63
(15.3–16.1 s) URLError [Errno 111] Connection refused   × 30   ← first old pod stopped
(23.3–24.1 s) URLError [Errno 111] Connection refused   × 21   ← second old pod stopped
(26.2–26.5 s, 34.2 s) URLError timed out                × 12
```
Two bursts of *Connection refused*, one per old pod, each ~1 s long. This is the classic endpoint-propagation race: when an old pod is deleted, Kubernetes **at the same time** sends SIGTERM to the container and removes the pod from the Service endpoints. uvicorn shuts down gracefully (finishes in-flight requests) but closes its listening socket immediately, while kube-proxy on the node has not yet removed the pod's iptables rule: for about a second new connections are still sent to a closed port. On my slow 4-CPU VM (the node, the API pods and the 12-thread load all compete for the same cores) kube-proxy is slower to react than on the reference laptop, so the race becomes visible. The timeouts are requests queued on a saturated pod at the switch.

**Fix** (added to `k8s/deployment.yaml`, the only change to the page's manifests):
```yaml
          lifecycle:
            preStop:
              sleep: {seconds: 5}    # native sleep action (Kubernetes ≥ 1.30): no shell needed in the image
```
The pod keeps serving for 5 s after it has been removed from the endpoints, then receives SIGTERM (5 s + shutdown stays far below the 30 s `terminationGracePeriodSeconds`).
```
kubectl apply -k k8s/       → deployment.apps/churn-api configured (revision 4, template changed)
kubectl get deployment churn-api -o jsonpath="{...lifecycle}"   → {"preStop":{"sleep":{"seconds":5}}}
```
### Re-run of the page's exact test with the fix
```
kubectl apply -f k8s/loadtest-pod.yaml ; Start-Sleep 10
kubectl set image deployment/churn-api api=churn-api:v3
kubectl rollout status deployment/churn-api --timeout=180s     → successfully rolled out
kubectl logs loadtest
requests ok=30415 failed=0 by model version={'2': 2406, '744563d55d1843988221f8fe69a8bb25': 28009}
```
**failed=0**, as on the page. 30 415 requests in 240 s = 127 req/s (≈ 2 500 customers/s, page: 194 req/s); 2 406 answers from v2 ≈ 19 s at 127 req/s = the 10 s sleep + the time for the first v3 pod to become ready (page: ~18 s). The lower rate is again the 4-CPU VM.

### Rollback
```
kubectl rollout undo deployment/churn-api        → rolled back
kubectl rollout status deployment/churn-api      → successfully rolled out
kubectl run check --rm -i --restart=Never --image=churn-api:local --image-pull-policy=IfNotPresent `
    --command -- python -c "import urllib.request; print(urllib.request.urlopen('http://churn-api/model').read().decode())"
{"version":2,"model_name":"churn-classifier","alias":"champion",...}
```
Expected `{"version":2,` → OK. With the fix, I also ran the rollback **under load** (load pod started 10 s before the undo):
```
requests ok=38968 failed=0 by model version={'744563d55d1843988221f8fe69a8bb25': 2314, '2': 36654}
```
(`kubectl rollout undo` prints a warning that it does not update the `last-applied-configuration` annotation: harmless here; the next `kubectl apply -k k8s/` takes the files as the truth again.)

### Question for the class – rollout history after the undo
First undo (before the fix), exactly the page's situation:
```
kubectl rollout history deployment/churn-api
REVISION  CHANGE-CAUSE
2         <none>
3         <none>
```
**Revisions 2 and 3.** An undo does not move backwards in the list: it creates a **new** revision (3) whose pod template is the one of revision 1, and revision 1 disappears because a Deployment never keeps two revisions with the same template (same ReplicaSet). A second undo would go back to v3 and renumber revision 2 as 4. To reach a precise revision: `kubectl rollout undo deployment/churn-api --to-revision=N`.

Confirmed later in my run: after the fix (rev 4 = local + preStop), the v3 rollout (rev 5) and the undo, the list is `2, 3, 5, 6`: revision 4 became 6.

### Tip – say why a revision exists
```
kubectl annotate deployment/churn-api kubernetes.io/change-cause="model v3 (dvc repro run 744563d5), preStop fix" --overwrite
kubectl rollout history deployment/churn-api
REVISION  CHANGE-CAUSE
2         <none>
3         <none>
4         <none>
5         model v3 (dvc repro run 744563d5), preStop fix
```
The annotation is recorded on the current ReplicaSet, so it must be set right after each rollout (or put in the manifest). After the undo, revision 6 shows `<none>` again: the undo copies revision 4, which had no change-cause.

`kubectl rollout status --timeout=…` exits non-zero if the new pods never become ready ("make rollouts fail loudly"): I used `--timeout=180s` everywhere.

## Step 5 – Autoscaling under load (advanced)
```
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
  serviceaccount/metrics-server created ... apiservice.apiregistration.k8s.io/v1beta1.metrics.k8s.io created
kubectl patch deployment metrics-server -n kube-system --type=json --patch-file patch.json
  deployment.apps/metrics-server patched
kubectl rollout status deployment/metrics-server -n kube-system   → successfully rolled out
kubectl top pods
NAME                         CPU(cores)   MEMORY(bytes)
churn-api-5894c95dcf-lmhsp   3m           129Mi
churn-api-5894c95dcf-zt7sm   3m           129Mi
```
Matches the page ("about 3m of CPU and 130 MiB per idle pod"). **PowerShell 5.1 note:** the page's `-p='[{"op":"add",...}]'` loses its inner double quotes when PS 5.1 passes it to a native exe, so I put the same JSON patch in a file and used `--patch-file` (identical effect).

Load pod again, HPA sampled every 15 s (`kubectl get hpa churn-api` in a loop, plus the pod count):
```
+0s    cpu: <unknown>/70%   2  6  2     (metrics not yet scraped for the new window)
+15s   cpu: 1%/70%          2  6  2
+31s   cpu: 113%/70%        2  6  2   pods=4
+46s   cpu: 341%/70%        2  6  4   pods=6
+61s   cpu: 237%/70%        2  6  6
+77s   cpu: 181%/70%        2  6  6
+107s  cpu: 191%/70%        2  6  6
+153s  cpu: 192%/70%        2  6  6
  ... (host stall: no sample between +153 s and +437 s)
+437s  cpu: 186%/70%        2  6  6
+454s  cpu: 92%/70%         2  6  6   (load ending)
+470s  cpu: 1%/70%          2  6  6
  ... 1% for 5 minutes ...
+777s  cpu: 1%/70%          2  6  2   ← scale-down
kubectl describe hpa churn-api
  Normal  SuccessfulRescale  New size: 4; reason: cpu resource utilization (percentage of request) above target
  Normal  SuccessfulRescale  New size: 6; reason: cpu resource utilization (percentage of request) above target
  Normal  SuccessfulRescale  New size: 2; reason: All metrics below target
kubectl logs loadtest
requests ok=32816 failed=0 by model version={'2': 32816}
```
Like the page: replicas 2 → 4 → 6 (max) about 45 s after the load starts, and back to 2 about **5 min (300 s stabilisation window) after the CPU dropped to 1%**. No request failed while pods were added. Formula at +31 s: 2 × 113 / 70 = 3.2 → 4; at +46 s: 4 × 341 / 70 = 19.5 → capped at 6.

**Difference:** the plateau is ~190% at 6 replicas (page: ~290%). 190% of the 250m request = 0.475 core per pod, × 6 = **2.85 cores**: the 6 pods, the load generator, the node's control plane and metrics-server share the **4 CPUs of the Docker VM**. That also explains the throughput: 32 816 requests in 240 s = **137 req/s with 6 pods**, barely more than the 127 req/s with 2 pods in Step 4: adding pods on a saturated node adds no capacity.

### Exercise
1. **Even with 6 replicas the CPU stays far above the target (here ~190%, page ~300%). What does it tell you, and what would you change?** The HPA is at its ceiling (`maxReplicas: 6`) and still wants more: 6 × 190 / 70 = 16 replicas. On a single-node kind cluster the pods also compete for the same cores, so more pods would not even help (my 6 pods gave 137 req/s vs 127 req/s for 2). In a real cluster: size `maxReplicas` from a capacity estimate (Step 1: ~88 req/s per pod here → peak load / 88 + headroom), add nodes or a cluster autoscaler so new pods get real CPU, and alert when the HPA sits at its maximum for more than a few minutes. Also set the requests from measurements (`kubectl top pods` under load: a busy pod uses ~0.5–1 core, far above 250m).
2. **Why CPU, and when would RPS or latency be better?** Inference here is CPU-bound and single-threaded: CPU follows the load closely and is available with metrics-server alone, no extra component. Requests per second, queue length or p95 latency (Prometheus adapter, KEDA) are better when the bottleneck is not the CPU (GPU, I/O, an external call, memory) or to scale *before* latency degrades, i.e. on the SLO itself; e.g. scale when p95 > 300 ms or when RPS per pod > ~70 (below the knee of ~88 found in Step 1).
3. **What could make requests fail during an update?** What I actually observed: **the endpoint-removal race**, where SIGTERM reaches the container before kube-proxy stops routing to it, giving *Connection refused* for ~1 s per old pod (107 failures). Fixed with a `preStop` sleep. Other causes: a readiness probe that says "ready" before the model is loaded (ours only answers `/health` after the lifespan loaded it); an app that drops in-flight requests on SIGTERM (uvicorn finishes them); a `terminationGracePeriodSeconds` shorter than the longest request plus the preStop delay; `maxUnavailable > 0` with too few replicas; a new image that crashes or answers 5xx (`rollout status --timeout` catches the first, not the second); or measuring through `kubectl port-forward`, which follows one pod.

### Commit and clean up
```
git add k8s loadtest/incluster.py
git commit -m "Deploy the API on Kubernetes with probes, rolling updates and an HPA"
kind delete cluster --name churn
```
(outputs in CHECKPOINT.md)

## Differences with the page (summary)
| Item | Page | Mine | Why |
|---|---|---|---|
| Locust 30 users | 91.6 req/s, p95 53 ms | 76.9 req/s, p95 160 ms | 4-CPU Docker Desktop VM + Windows port proxy vs 16-core Linux laptop |
| Knee | 40 users, ~103–107 req/s | 40 users, ~88–90 req/s | same; one core saturated (docker stats 105%) |
| Node version | v1.27.3 | v1.37.0 | kind 0.33 node image |
| Rolling update | failed=0 | **failed=107 → fixed → 0** | endpoint-removal race on a slow node; `preStop: sleep 5 s` added to deployment.yaml |
| Load-pod rate | 194 req/s | 127 req/s (2 pods), 137 req/s (6 pods) | 4 CPUs shared by node, pods and load |
| HPA plateau at 6 pods | ~290% | ~190% | node CPU saturated (6 × 0.475 core ≈ 2.85 of 4 cores) |
| metrics-server patch | `-p='[...]'` | `--patch-file` | PS 5.1 strips inner quotes of native-exe arguments |
| New model version | a new run id | the champion's run id `744563d5…` | Lab 3.3 changed only the threshold, no retrain; still distinguishable from `'2'` |
