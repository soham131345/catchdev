import json
import subprocess
from click.testing import CliRunner
from catchdev.cli import main
from catchdev.engine import Engine
from catchdev.config import load_config
from catchdev.evidence import write_evidence,read_evidence
from catchdev.ai.service import accept_repair,repairable,write_agent_package
from catchdev.ai.testproof import execute_test_proposal

def failing_evidence(repo,path):
    (repo/'value.txt').write_text('broken\n')
    e=Engine(repo).verify(load_config(repo/'.catchdev.toml'),'main'); write_evidence(e,path); return e

def test_agent_bounded_repair_closes_only_after_verify(git_repo,tmp_path):
    e=failing_evidence(git_repo,tmp_path/'before.json'); ids=repairable(e.to_dict()); assert ids
    root=write_agent_package(tmp_path/'request','repair',e.to_dict(),ids)
    assert (root/'prompt.md').is_file()
    diff='--- a/value.txt\n+++ b/value.txt\n@@ -1 +1 @@\n-broken\n+ok\n'
    proposal=tmp_path/'proposal.json'; proposal.write_text(json.dumps({'schema_version':'catchdev.ai.repair.v0','summary':'Restore expected value','unified_diff':diff,'observation_ids':ids}))
    assert accept_repair(e.to_dict(),proposal,git_repo)['status']=='AWAITING_APPROVAL'
    assert (git_repo/'value.txt').read_text()=='broken\n'
    assert accept_repair(e.to_dict(),proposal,git_repo,approved=True)['status']=='APPLIED'
    post=Engine(git_repo).verify(load_config(git_repo/'.catchdev.toml'),'main')
    assert post.exit_code==0

def test_cli_offline_replay_and_history(git_repo,tmp_path,monkeypatch):
    e=failing_evidence(git_repo,tmp_path/'e.json'); monkeypatch.chdir(git_repo)
    runner=CliRunner(); result=runner.invoke(main,['replay-policy',str(tmp_path/'e.json'),'--offline'])
    assert result.exit_code==1 and 'original_verdict' in result.output
    result=runner.invoke(main,['history','add',str(tmp_path/'e.json'),'--store',str(tmp_path/'h.db')]); assert result.exit_code==0
    result=runner.invoke(main,['history','list','--store',str(tmp_path/'h.db')]); assert e.run_id in result.output

def test_candidate_test_proof_labels(git_repo):
    (git_repo/'value.txt').write_text('broken\n')
    subprocess.run(['git','add','value.txt'],cwd=git_repo,check=True)
    subprocess.run(['git','commit','-m','break base'],cwd=git_repo,check=True,capture_output=True)
    (git_repo/'value.txt').write_text('ok\n')
    diff='--- /dev/null\n+++ b/test_candidate.py\n@@ -0,0 +1,3 @@\n+from pathlib import Path\n+def test_value():\n+    assert Path("value.txt").read_text().strip() == "ok"\n'
    result=execute_test_proposal(git_repo,'main',diff,'python -m pytest -q test_candidate.py')
    assert result['base']=='FAIL' and result['current']=='PASS' and result['proof']=='BASE_FAIL_CURRENT_PASS'
    (git_repo/'value.txt').write_text('broken\n')
    result=execute_test_proposal(git_repo,'main',diff,'python -m pytest -q test_candidate.py')
    assert result['proof']=='INCONCLUSIVE'
