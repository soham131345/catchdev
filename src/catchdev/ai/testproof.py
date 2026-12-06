"""Execute an approved candidate test in both isolated snapshots for honest proof labels."""
from __future__ import annotations
import subprocess
from pathlib import Path
from ..gitops import resolve_revisions,create_snapshots
from .patch import apply_patch
from .service import proof_label

def execute_test_proposal(repo: str|Path,base: str,diff: str,command: str,timeout: int=120) -> dict:
    root=Path(repo).resolve(); revisions=resolve_revisions(root,base); snaps=create_snapshots(root,revisions,"revision-deps",[])
    try:
        results={}
        for side,path in [("base",snaps.base),("current",snaps.current)]:
            try:
                apply_patch(diff,path,allow_test_edits=True)
            except Exception:
                results[side]="NOT_APPLICABLE" if side=="base" else "UNKNOWN"; continue
            run=subprocess.run(command,shell=True,cwd=path,capture_output=True,text=True,timeout=timeout)
            results[side]="PASS" if run.returncode==0 else "FAIL"
        return {**results,"proof":proof_label(results["base"],results["current"])}
    finally: snaps.cleanup(root)
