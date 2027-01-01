---
name: check-deployment
description: Check the reconciled production deployment on the home Kubernetes cluster. Use when asked to check the deployment, check prod, see if reconciled is up or down, get deployment status, find what version is deployed, verify a deploy or rollout, or diagnose the live app. Covers pods, rollouts, the public HTTPS endpoint, TLS, running commit, Postgres, the bank-sync CronJob and drift from the manifests on the jumpbox.
---

# Check the reconciled deployment

Production runs in the `reconciled` namespace on Vincent's home Kubernetes
cluster. The cluster is only reachable through the jumpbox
`root@172.21.2.163` (`charon.olympus.internal`), which has `kubectl`, and
only from Vincent's local network or VPN. If SSH cannot connect, say so and
stop; the cluster is not reachable from outside that network and no other
host is a substitute.

The check is read-only unless the user asks you to change something.

## Run the check

```bash
.claude/skills/check-deployment/check.sh
```

It exits `0` when healthy (warnings allowed), `1` when it finds problems and
`2` when the jumpbox is unreachable. It prints these sections:

| Section | What it proves |
|---|---|
| Workloads | every Deployment has its desired replicas ready, rollouts are complete, no pod is failed or unready |
| Public endpoints | `/` is 200, `/api/auth/me/` is 401 (backend reached), `/mcp` is 405 (routed to backend), HTTP redirects to HTTPS |
| TLS certificate | cert-manager `Certificate` is Ready and the certificate has more than 14 days left |
| Running versions | the commit the backend and frontend images were built from, and whether they match |
| Database | `pg_isready` succeeds and the PVC is Bound |
| Bank-sync CronJob | not suspended and it succeeded in the last 48 hours |
| Recent warning events | the last five `type=Warning` events in the namespace |
| ArgoCD Application | `reconciled` is Synced and Healthy, with the homelab commit it last synced |
| Manifest drift | live resources match the YAML in `/root/cluster/argo/reconciled/manifests` (secrets excluded) |

Override defaults when something moves:

```bash
RECONCILED_JUMPBOX=root@host RECONCILED_HOST=other.example \
  .claude/skills/check-deployment/check.sh
```

## Live layout

These are the names that exist on the cluster. Do not infer them from this
repo's `k8s/` directory, which is a generic template (see gotchas).

| Thing | Value |
|---|---|
| Namespace | `reconciled` |
| URL | https://reconciled.mangelschots.org |
| Ingress | `reconciled` (class `traefik`), `reconciled-http` for the HTTPS redirect, and `reconciled-admin` for `/admin`, which only the local network can open |
| Deployments | `reconciled-backend`, `reconciled-frontend`, `postgres` (a Deployment, not a StatefulSet) |
| Services | `reconciled-backend-svc:8000`, `reconciled-frontend-svc:80`, `postgres-svc:5432` |
| PVC | `postgres-data`, 5Gi, `truenas-iscsi` |
| CronJob | `bank-sync`, `30 11 * * *` UTC (daily) |
| Manifests | `/root/cluster/argo/reconciled/manifests/*.yaml`, a checkout of the `homelab2` repository |
| ArgoCD | Application `reconciled` in `argocd`: automatic sync, prune and selfHeal |
| Secrets | `reconciled-secrets`, `reconciled-oauth` and `bank-sync-hc`, each from a SealedSecret |
| Images | `ghcr.io/vmangelschots/reconciled-{backend,frontend}:latest` |

ArgoCD applies what is pushed to `homelab2` and undoes changes made by hand
with `kubectl`. Drift therefore usually means that the checkout on the jumpbox
has edits that aren't pushed, is behind, or that a sync is failing: look at the
ArgoCD section first.

Expected healthy state: three pods `Running` and `1/1` (`reconciled-backend-*`,
`reconciled-frontend-*`, `postgres-*`), plus old `bank-sync-*` pods in
`Completed`. The backend and frontend run the same version.

## The demo environment

A second, public demo runs on the same cluster in the `reconciled-test`
namespace: https://reconciled-test.mangelschots.org, login
`demo` / `demo-pass-123`. Its data is disposable and replaced daily at 04:00 UTC
by the `reset-demo` CronJob, and `update.sh` rolls it onto each new `latest`
image every 5 minutes. It shares no database, Secret or storage with production,
so it is not part of this check. Its manifests and README are in the repository
at `k8s/test/`; the jumpbox copy is `/root/cluster/argo/reconciled-test/`.

## Gotchas

- **Public `/health` is not the backend health check.** The ingress sends
  everything that is not `/api`, `/mcp`, `/admin` or `/static` to the
  frontend, and nginx answers `/health` with `index.html` and a 200. The
  backend's real `/health` is only used by the in-cluster probes. Test the
  backend through `/api/auth/me/` (401) instead.
- **`BANK_SYNC_TIMES` is only a hint.** The app uses it to tell members when
  the next sync is; the CronJob's own schedule decides when it runs. The two
  have differed before, so trust the CronJob, and report a difference.
- **Read the version from the container, not the log.** The startup line with
  the version rotates out of the log of a long-running container. Use
  `kubectl -n reconciled exec deploy/reconciled-frontend -- printenv APP_VERSION`.
- **`Completed` pods are normal.** `successfulJobsHistoryLimit: 1` keeps one
  bank-sync pod around, and replaced app pods can stay listed for weeks. A
  completed pod is not a crash.
- **Restart counts are cumulative.** An old restart is not an outage; look at
  the pod's age and `--previous` logs before calling it one.
- **The repo's `k8s/` is not what runs here.** It uses an nginx ingress,
  `budget.example.com`, and resources named `backend`, `frontend` and `db`.
  Applying it to this cluster would create a second, broken copy. The live
  manifests live on the jumpbox.
- **Never print or diff the real secrets.** Don't read the values of the live
  Secrets or paste them into the chat. The check skips every manifest that
  holds a Secret or SealedSecret.
- **Ahead of production is normal.** The deployed commit is whatever
  `origin/main` was when the images were last built. A feature branch can be
  ahead; compare with `git rev-parse --short origin/main` (fetch first when
  verifying a fresh deploy). A mismatch between backend and frontend versions
  is the real problem.

## Dig deeper

All read-only:

```bash
ssh root@172.21.2.163
kubectl -n reconciled get pods -o wide
kubectl -n reconciled describe pod <pod>
kubectl -n reconciled logs deploy/reconciled-backend --tail=200
kubectl -n reconciled logs deploy/reconciled-backend -c migrate
kubectl -n reconciled logs deploy/reconciled-backend --previous
kubectl -n reconciled get events --sort-by=.lastTimestamp
kubectl -n reconciled get endpoints
kubectl -n reconciled describe certificate reconciled-mangelschots-org-tls
```

| Symptom | Look at |
|---|---|
| `ImagePullBackOff` / `ErrImagePull` | `kubectl describe pod`; the GHCR image or tag, or a pull secret |
| Backend stuck in `Init` | `logs deploy/reconciled-backend -c migrate`, then `-c wait-for-postgres`; usually DB config or the database not ready |
| `CrashLoopBackOff` | current and `--previous` logs; often a missing secret key or bad config |
| 502/504 from the hostname | `get endpoints`: no endpoints means the pods are not Ready or the Service selector is wrong |
| Certificate not Ready | `describe certificate`; then cert-manager and the DNS01 challenge |
| CronJob failed | `kubectl -n reconciled get jobs` and the failed job pod's logs |
| Frontend loads but the app misbehaves | compare backend and frontend versions; reload the page, then check the browser console |

## Deploying or updating (only when asked)

There are two kinds of change:

- **A new version of the app** needs only a restart, because the images use
  `:latest`. ArgoCD doesn't do this: nothing changes in git.
- **A changed manifest** is committed and pushed to `homelab2`; ArgoCD applies
  it. Don't use `kubectl apply` or `edit`: ArgoCD undoes it.

Before pulling a new image, check that CI has actually built one:

```bash
gh run list --workflow CI --limit 3
```

CI pushes `sha-<commit>` and `latest` for every green push to `main`, so the
deployed commit should match the newest successful `main` build.

Because the images use `:latest` and an unchanged Deployment does not restart,
pulling a newly built image needs a rollout restart:

```bash
ssh root@172.21.2.163 'kubectl -n reconciled rollout restart deploy/reconciled-backend deploy/reconciled-frontend'
ssh root@172.21.2.163 'kubectl -n reconciled rollout status deploy/reconciled-backend --timeout=300s'
```

Pods read a changed ConfigMap only when they start, so restart them after
ArgoCD has applied it. After any change, rerun the check.

## Reporting

Answer the user's actual question first: is it up, and what is running?
Mention the deployed commit, any warnings from the check, and the one next
step that matters. Summarize; do not paste the whole script output unless it
is short or the user asked for it.
