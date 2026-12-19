# CI/CD: test on main, deploy from live

The repository uses two GitHub Actions workflows:

| Workflow | Trigger | What it does |
|---|---|---|
| `CI` (`.github/workflows/ci.yml`) | Push/PR to `main` or `live` | Secret scan, Python tests, Worker tests, public bundle build and validation |
| `Deploy live` (`.github/workflows/deploy.yml`) | Push to `live` or manual dispatch on `live` | Runs secret scan, Python and Worker tests, builds the validated bundle, uploads changed R2 objects, deploys the Worker, runs live smoke checks |

`main` is the integration branch. `live` is the deployment pointer and should
only move forward from `main` after CI is green.

Both workflows build the bundle with `scripts.ci_bundle_check`, which reads each
published subject's existing Library manifest and rebuilds that subject with its
own seed count (for example MAT406 has 12 seeds, ICT502 has 20). This avoids a
hard-coded subject list and avoids requesting seeds a subject does not publish.

## One-time GitHub setup

1. **Repository secrets** (Settings → Secrets and variables → Actions):

   | Secret | Purpose |
   |---|---|
   | `CLOUDFLARE_API_TOKEN` | Worker deployment (`wrangler deploy`) |
   | `CLOUDFLARE_ACCOUNT_ID` | Cloudflare account ID |
   | `R2_ACCOUNT_ID` | R2 S3 endpoint account ID (can equal the Cloudflare account ID) |
   | `R2_BUCKET` | Optional; defaults to `exampapers` |
   | `R2_ACCESS_KEY_ID` | R2 S3 access key |
   | `R2_SECRET_ACCESS_KEY` | R2 S3 secret key |
   | `R2_ENDPOINT` | Optional custom S3 endpoint |

2. **Environment `production`** (Settings → Environments):
   - Add required reviewers (the owner) for manual approval before deployment.
   - Restrict deployment branches to `live`.

3. **Protect the `live` branch** (Settings → Branches):
   - Require a pull request or require status checks before merging.
   - Required checks: `python`, `worker`, `bundle` from the `CI` workflow.
   - Block direct pushes and force pushes (owner bypass is optional).
   - Only fast-forward `main` into `live`.

## Promote `main` to live

```bash
git checkout main
git pull --ff-only
git checkout live
git merge --ff-only main
git push origin live
```

Pushing `live` runs `Deploy live`. With `production` environment protection,
the R2 upload, Worker deployment and smoke checks wait for approval.

## Rollback

Prefer reverting the bad commit on `main`, then fast-forwarding `live` again.
For an emergency rollback, move `live` back to the previous good commit and
approve the resulting deploy:

```bash
git checkout live
git reset --hard <previous-good-live-commit>
git push --force-with-lease origin live
```

## Gate C safety

`build_public_bundle` only includes subjects whose `subject.json` publication
permission is allowed. A new subject still needs its Gate C approval recorded
before it can appear in the automatically deployed bundle. The `production`
environment reviewer is the final human check for everything else.
