"""Generate a clean merge that violates a protected config requirement."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from forkbridge.cli import main

with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    repo = root / "repo"
    repo.mkdir()
    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def commit(file, text):
        (repo / file).write_text(text, encoding="utf-8")
        git("add", "--", file)
        git("commit", "-m", file)
    git("init", "-b", "main")
    git("config", "user.name", "Demo")
    git("config", "user.email", "demo@example.invalid")
    commit("config.json", '{"enabled":true}')
    git("branch", "upstream")
    commit("CUSTOM.md", "Fork requires enabled feature")
    git("switch", "upstream")
    commit("config.json", '{"enabled":false}')
    git("switch", "main")
    policy = root / "contracts.json"
    policy.write_text(json.dumps({"version":1,"contracts":[{"id":"feature-enabled","kind":"json_equals","path":"config.json","pointer":"/enabled","value":True}]}))
    sys.exit(main(["verify","--repo",str(repo),"--fork","main","--upstream","upstream","--contracts",str(policy)]))
