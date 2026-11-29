# Security policy

Experimental software; no production security guarantee. Only the current development version is supported. Do not run the tool on an untrusted local Git repository or with privileged credentials. Use an isolated worker and keep policy separate from the candidate. The CLI does not check out or run repository code and does not push or modify the source checkout. Git itself is a dependency and may have vulnerabilities. No sandbox claim is made.

Do not publish credentials or exploit details in public issues. If private vulnerability reporting is available on the repository, use it; otherwise contact the maintainer privately via a published contact channel. Do not include real secrets in reports or fixtures.


Git invocations are restricted to the local file protocol and disable lazy fetching and Git replace refs. Repository paths, contract IDs, conflict paths, and object IDs are metadata, and should still be treated as untrusted text. Keep credentials out of policy literals, policy IDs, paths, and all report inputs. The compact report omits file paths and blob IDs. It still contains operator-selected contract IDs.

Resolution verification checks the exact ordered parents and the declared policy. It does not grant write access or merge approval. The CLI, Action, and stdio server require no model or GitHub access token for verification of local objects.
