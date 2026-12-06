"""Zero-cost bounded repair demo. Creates a disposable repository and a validated agent proposal."""
from __future__ import annotations
import json,subprocess,tempfile
from pathlib import Path
from catchdev.config import load_config
from catchdev.engine import Engine
from catchdev.ai.service import write_agent_package,repairable,accept_repair
from catchdev.evidence import write_evidence

def git(repo,*args): subprocess.run(["git",*args],cwd=repo,check=True,capture_output=True)
def main():
    root=Path(tempfile.mkdtemp(prefix="catchdev-agent-demo-")); git(root,"init","-q","-b","main"); git(root,"config","user.email","demo@catchdev.invalid"); git(root,"config","user.name","CatchDev Demo")
    (root/"value.txt").write_text("ok\n"); (root/"check.py").write_text("from pathlib import Path\nraise SystemExit(Path('value.txt').read_text().strip() != 'ok')\n")
    (root/".catchdev.toml").write_text('[run]\nbase="main"\n[checks.behavior]\nrunner="process"\ncommand="python check.py"\n'); git(root,"add","."); git(root,"commit","-qm","base")
    (root/"value.txt").write_text("broken\n"); before=Engine(root).verify(load_config(root/".catchdev.toml"),"main"); write_evidence(before,root/"before.json")
    ids=repairable(before.to_dict()); write_agent_package(root/"agent-request","repair",before.to_dict(),ids)
    rejected={"schema_version":"catchdev.ai.repair.v0","summary":"Bad proposal","unified_diff":"--- a/.catchdev.toml\n+++ b/.catchdev.toml\n","observation_ids":ids}
    (root/"bad.json").write_text(json.dumps(rejected))
    try: accept_repair(before.to_dict(),root/"bad.json",root)
    except Exception as exc: print("Rejected forbidden proposal:",exc)
    good={"schema_version":"catchdev.ai.repair.v0","summary":"Restore behavior","unified_diff":"--- a/value.txt\n+++ b/value.txt\n@@ -1 +1 @@\n-broken\n+ok\n","observation_ids":ids}
    (root/"proposal.json").write_text(json.dumps(good)); accept_repair(before.to_dict(),root/"proposal.json",root,approved=True)
    after=Engine(root).verify(load_config(root/".catchdev.toml"),"main"); write_evidence(after,root/"after.json")
    print("Before:",before.verdict,before.exit_code,"After:",after.verdict,after.exit_code); print("Artifacts:",root)
    if before.exit_code!=1 or after.exit_code!=0: raise SystemExit(2)
if __name__=="__main__": main()
