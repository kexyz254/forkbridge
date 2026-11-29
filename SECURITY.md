# Security policy

Experimental software; no production security guarantee. Only the current development version is supported. Do not run the tool on an untrusted local Git repository or with privileged credentials. Use an isolated worker and keep policy separate from the candidate. The CLI does not check out or run repository code and does not push or modify the source checkout. Git itself is a dependency and may have vulnerabilities. No sandbox claim is made.

Do not publish credentials or exploit details in public issues. If private vulnerability reporting is available on the repository, use it; otherwise contact the maintainer privately via a published contact channel. Do not include real secrets in reports or fixtures.
