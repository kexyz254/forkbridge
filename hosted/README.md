# Run a hosted pilot check

This operator-run worker verifies public GitHub pull requests and emits a bounded JSON report. It fetches Git objects without credentials into a disposable bare repository, confirms the fetched head matches the GitHub PR metadata, then uses ForkBridge's static verifier.

From the repository root on the pilot host, build the worker image.

```sh
docker build -f hosted/Dockerfile -t forkbridge-pilot .
```

Run one approved public PR per disposable container. Replace `OWNER/REPO`, `123`, and the required path with the details from the pilot request.

```sh
timeout 5m docker run --rm --init --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges --memory=768m --cpus=1 --pids-limit=64 \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=1g,mode=1777 \
  forkbridge-pilot OWNER/REPO 123 --require-file .github/workflows/deploy.yml
```

Omit `--require-file` to read `.github/forkbridge-policy.json` from the fetched base commit. Share the PR URL and summary using the selected base and head commit IDs in the envelope. The exit codes match [the ForkBridge protocol](../README.md#agent-and-ci-protocol). If the PR has moved since the run, request a new check before acting on the verdict.

Use a dedicated Linux pilot host with outbound access limited to GitHub API and Git endpoints. Approve each public repository before running it, and start with small repositories. The worker uses full history and may report an error when it hits memory, disk, time, or GitHub rate limits. Never mount host files, service credentials or the Docker socket into the worker.

## Before accepting paid subscriptions

- Deploy and verify the worker on a dedicated host. Measure time and storage per run before setting usage limits.
- Register a GitHub App, validate signed webhooks, and run a controlled pilot installation. Scope short-lived installation tokens to the selected repository and permissions. Keep credentials outside the verifier.
- Add tenant isolation, access checks, per-tenant usage limits, and documented evidence retention before accepting private repositories.
- Configure a payment processor and connect subscription state to access before enabling checkout.
