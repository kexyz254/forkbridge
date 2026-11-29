# Replaying an upstream update against an early yt-dlp release

This case compares a historical yt-dlp release to two commits from youtube-dl. The example policy protects the fork's `youtube_dlc/__main__.py` entry point. It was written for this replay.

| Fork commit | Upstream commit | ForkBridge 0.2.0 | Exit |
| --- | --- | --- | --- |
| `298f597b4f3f65b6d59407745e7a8097d20cfd5a` | `adae9e844b0a40bf686a142a20c7ca30e4e1145b` | `verified` | 0 |
| Same fork commit | `5014bd67c22b421207b2650d4dc874b95b36dda1` | `conflict` | 11 |

The first comparison produced candidate tree `cfe7b4f2b0beee8c0e88b4b398a4669082e5407c`. The entry point had the same blob ID on both sides of the comparison. The second comparison stopped at the Git conflict. Both comparisons resolved merge base `c5764b3f89b66e0148a186490f522ae7c259a55e`.

## Reproduce

Install [ForkBridge 0.2.0](https://github.com/kexyz254/forkbridge/releases/tag/v0.2.0). In a scratch directory, fetch the two public tags into an empty bare repository. ForkBridge reads committed files from the repository without checking out either project.

```sh
git init --bare history.git
git -C history.git fetch --no-tags https://github.com/ytdl-org/youtube-dl.git \
  refs/tags/2021.12.17:refs/tags/upstream-2021.12.17
git -C history.git fetch --no-tags https://github.com/yt-dlp/yt-dlp.git \
  refs/tags/2021.01.16:refs/tags/fork-2021.01.16

cat > policy.json <<'JSON'
{"version":1,"contracts":[{"id":"fork-python-entrypoint","kind":"exists","path":"youtube_dlc/__main__.py"}]}
JSON

forkbridge verify --repo history.git \
  --fork 298f597b4f3f65b6d59407745e7a8097d20cfd5a \
  --upstream adae9e844b0a40bf686a142a20c7ca30e4e1145b --contracts policy.json

forkbridge verify --repo history.git \
  --fork 298f597b4f3f65b6d59407745e7a8097d20cfd5a \
  --upstream 5014bd67c22b421207b2650d4dc874b95b36dda1 --contracts policy.json
```

Sources: [yt-dlp release](https://github.com/yt-dlp/yt-dlp/releases/tag/2021.01.16), [youtube-dl documentation change](https://github.com/ytdl-org/youtube-dl/commit/adae9e844b0a40bf686a142a20c7ca30e4e1145b), [youtube-dl release](https://github.com/ytdl-org/youtube-dl/releases/tag/2021.12.17).
