# Lab 1.4 - Version, share, travel back in time

## My results
| Step | Output |
|---|---|
| 1. DVC init | DVC 3.x in the `train` extra; `.dvc/config`, `.dvcignore` committed (`586f577`) |
| 2. Track the raw data | `data/raw/customers.csv.dvc`: md5 `b71192fbd06b7f9d784905b93a51e858`, size 314469 (same as the page); tag `data-v1` (`e09a6d7`) |
| 3. Remote + push | local remote `storage` (a folder standing in for a cloud bucket), `1 file pushed` (`ade1633`) |
| 4. Lose the data, get it back | deleted file and cache; `dvc pull` restored it; `make train` gave the same metrics |
| 5. New version on a branch | branch `new-export`, 8000 customers, seed 2025 (`403bb95`); back on main, `dvc checkout` restored 5026 lines |
| 6. Colleague clone | `uv sync --extra train`, `dvc pull`, `make train` -> same metrics, no files sent by hand |

Extra fix: the schema regex for customer ids accepted only 3-digit seeds; seed 2025 gives ids like `C2025-000001`, so the regex was widened (`93c864f`).

## Questions
- **What goes where:** Git stores code, `params.yaml`, the `.dvc` pointers and `.dvc/config`; the remote stores the data, named by hash.
- **`dvc checkout`:** restores only tracked files; `data/processed/` and `models/` are rebuilt by `make train`.
- **`git switch new-export` without `dvc checkout`:** `dvc status` reports the data as modified (pointer is new, file is old); `dvc checkout` fixes it.
- **`dvc get . data/raw/customers.csv --rev data-v1 -o <file>`:** gets an old version without switching branches.
- **Step 7 (cloud remote, not run):** `dvc[s3]` remote; credentials go in `.dvc/config.local` with `--local`, which Git ignores. In CI, use OIDC.
- **Step 8 (gc):** always use `--all-tags --all-branches`, otherwise `data-v1` is deleted; inform the team before `--cloud`.
- **Step 9 (import, not run):** `dvc import` from a data registry repo, `dvc update` to follow a new version.

## Difference
- The DVC remote of this folder is an absolute path (`C:/Users/LOQ/mlops/dvc-storage`). From Day 2 on, the remote is the relative `MLopS\dvc-storage`.
