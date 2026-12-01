# Verify a fork's merge resolution

After resolving an upstream conflict, check that the committed resolution still meets your fork's requirements. This guide uses the released ForkBridge v0.4.0 CLI. Run it alongside your usual PR review and CI.

## Try it on your next sync

1. Before merging, record the exact fork commit and incoming upstream commit. Use your fork's policy from that baseline, or write one rule for something you already check by hand and save it outside the checkout.
2. Resolve and commit the merge on a review branch that started at the fork commit. The resolution must have two parents in order: the fork commit first, the incoming upstream commit second. Keep all three commits reachable from local branches or refs in a trusted checkout with complete history.
3. Run the check with those three commit IDs. Here `policy` points to the trusted file from step 1.

```sh
forkbridge verify --repo . --fork "$fork" --upstream "$upstream" \
  --resolution "$resolution" --contracts "$policy"
```

Start with the verdict and each rule's baseline and candidate results. A regression means the rule passed on the fork baseline and failed in the committed resolution. If either parent differs, the verdict is inconclusive. Confirm the commits and rerun if the proposed merge changes. This mode is for two-parent merge commits. Use the original fork's normal review checks for squash or rebase workflows.

The reusable [advisory PR workflow](pr-review.md) automatically compares the current base and head. Use the explicit command above to record the original upstream parent and verify the exact resolution against it.

## Replay a real upstream merge

In [Pi Agent Desktop's merge of Pi Web v0.9.0](https://github.com/abcwyc/pi-agent-desktop/commit/7dbd35f20223c7a57652394f49f65cf735301350), a warning banner lost the callback that let users dismiss it. The merge commit reported a clean type check and 1,101 passing tests. The [follow-up repair](https://github.com/abcwyc/pi-agent-desktop/commit/2dd1996f9d61fc79951376a4eee585e159a93980) restored the callback. The rule below was written for this retrospective replay.

In an empty directory with ForkBridge v0.4.0 installed, fetch the public history without a checkout and create the policy:

```sh
git clone --bare https://github.com/abcwyc/pi-agent-desktop.git pi-agent-desktop.git
cat > wiring-policy.json <<'JSON'
{
  "version": 1,
  "contracts": [
    {"id": "keep-warning-dismiss-callback", "kind": "contains", "path": "components/ChatInput.tsx", "value": "onDismiss={onDismissModelScopeWarnings}"}
  ]
}
JSON
```

Run these three checks. The first stops at Git's conflict. The second checks the published resolution and identifies the missing callback. The third checks the repaired tree as a descendant of the original fork commit.

```sh
fork=88285a40dba2e0a91adbd99f2ddf59971342e67d
upstream=0d1df12130c5069d86484051435a40d49e49db94
resolution=7dbd35f20223c7a57652394f49f65cf735301350
repair=2dd1996f9d61fc79951376a4eee585e159a93980

forkbridge verify --repo pi-agent-desktop.git --fork "$fork" --upstream "$upstream" \
  --contracts wiring-policy.json --summary
forkbridge verify --repo pi-agent-desktop.git --fork "$fork" --upstream "$upstream" \
  --resolution "$resolution" --contracts wiring-policy.json --summary
forkbridge verify --repo pi-agent-desktop.git --fork "$fork" --upstream "$repair" \
  --contracts wiring-policy.json --summary
```

Expected verdicts are `conflict` (exit 11), `regression` (exit 10), and `verified` (exit 0), in that order. The last two reports identify the trees of the published merge and repair. A passing rule confirms that the callback text is present. Keep the normal behavior tests for the warning banner.

## Share what changed in review

If you try this on a real sync, tell us whether the verdict changed what you reviewed, how long setup took, and whether you would use it on the next sync. For a public fork, include the sync PR and the requirement you chose before verification. For a private fork, share a general description and keep commit IDs and policy values private. [Pilot feedback](https://github.com/kexyz254/forkbridge/issues/3)
