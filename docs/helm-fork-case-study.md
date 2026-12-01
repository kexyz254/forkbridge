# Replaying a GitGuardian Helm chart sync

[GitGuardian's Helm charts PR #66](https://github.com/GitGuardian/gitguardian-helm-charts/pull/66) synced its public fork with CloudPirates upstream. The PR describes manually resolved conflicts and calls out fork-specific MinIO pod labeling that needed to survive.

I replayed three snapshots from public history using ForkBridge v0.4.0. The rules for this replay were written by ForkBridge, and the GitGuardian maintainers did not participate in the test.

| Snapshot | Result |
| --- | --- |
| Original fork base against the incoming upstream commit | `conflict`, next action `resolve_merge_conflicts` |
| Published conflict-resolution merge commit, rechecked against the original parents | `verified`, four requirements preserved |
| Final PR head checked by the hosted pilot worker | `verified`, one file-presence requirement preserved |

The four rules check for the fork-specific schema workflow, the MinIO pod-label helper, and its references in both the deployment and bucket initialization templates. These checks establish that the named files and template literals survived. Helm rendering and behavior need their own tests.

## Reproduce the conflict and resolution

In an empty scratch directory, use a POSIX shell with Python 3.11+ and Git 2.38+.

```sh
python -m pip install forkbridge==0.4.0
git init --bare history.git
git -C history.git fetch --no-tags https://github.com/GitGuardian/gitguardian-helm-charts.git \
  3595cb3409a3af6066ee94f79e80e01ccce71fa0:refs/heads/base \
  refs/pull/66/head:refs/heads/pr-66

cat > policy.json <<'JSON'
{"version":1,"contracts":[{"id":"fork-schema-workflow","kind":"exists","path":".github/workflows/generate-schema-gitguardian.yaml"},{"id":"minio-labels-helper","kind":"contains","path":"charts/minio/templates/_helpers.tpl","value":"define \"minio.podLabels\""},{"id":"minio-deployment-uses-labels","kind":"contains","path":"charts/minio/templates/deployment.yaml","value":"include \"minio.podLabels\""},{"id":"minio-bucket-init-uses-labels","kind":"contains","path":"charts/minio/templates/bucket-init-job.yaml","value":"include \"minio.podLabels\""}]}
JSON

base=3595cb3409a3af6066ee94f79e80e01ccce71fa0
upstream=a9fbd89d46baeb807d854997a5ad6b273877c27b
resolution=bdb9897fcc57e41025497978e72904599cfaa236

code=0
forkbridge verify --repo history.git --fork "$base" --upstream "$upstream" \
  --contracts policy.json --summary || code=$?
test "$code" -eq 11

forkbridge verify --repo history.git --fork "$base" --upstream "$upstream" \
  --resolution "$resolution" --contracts policy.json --summary
```

The passing resolution candidate tree is `f786b117f54f47e27f6eedc37ffe51910c4c1e1a`. See the [published resolution commit](https://github.com/GitGuardian/gitguardian-helm-charts/commit/bdb9897fcc57e41025497978e72904599cfaa236).

## Reproduce the hosted pilot check

From a checkout of ForkBridge, run the pilot worker on the public PR. See the [worker instructions](../hosted/README.md) for Docker setup and resource limits.

```sh
PYTHONPATH=src python hosted/public_pr.py GitGuardian/gitguardian-helm-charts 66 \
  --require-file .github/workflows/generate-schema-gitguardian.yaml
```

The recorded PR head was `df48cd3e0b53254f36d7b27a30c883172eaec225`. It returned one preserved requirement and `continue_review`. [Request a pilot on your own public sync PR](https://github.com/kexyz254/forkbridge/issues/new?template=hosted-pilot.yml).
