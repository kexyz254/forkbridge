# Launch plan

## Audience

Maintainers of long-lived forks who regularly merge upstream. Ask for one requirement that their fork must preserve and use public history or a synthetic example in any shared report.

## Share with maintainers

**ForkBridge checks what a clean Git merge can miss.** Give it a small JSON policy that describes the file or configuration your fork needs. The GitHub Action checks the fork and its proposed upstream merge, blocks regressions, and leaves a report with both commit IDs and the contract verdict.

[Download the release](https://github.com/kexyz254/forkbridge/releases), run [the clean-merge regression demo](../examples/demo.py), or [replay a historical yt-dlp update](case-study.md). If you maintain a fork, which requirement would you want to protect before the next upstream merge?

## Distribution and feedback

1. Share the release and case study in communities that welcome project announcements.
2. Ask maintainers to try a single contract on a public fork and report setup friction, incorrect verdicts, or policies they cannot express.
3. Add useful cases to the public benchmarks and track repeat use, policy coverage and changes made after feedback.
4. Follow the [publishing guide](distribution.md) for PyPI and Marketplace.
