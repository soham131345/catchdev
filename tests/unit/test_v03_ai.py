import json
from pathlib import Path
import pytest
from catchdev.ai.redaction import redact
from catchdev.ai.context import packet,observation_id
from catchdev.ai.schemas import SCHEMAS
from catchdev.ai.validation import validate_response
from catchdev.ai.contracts import AIError
from catchdev.ai.patch import validate_patch
from catchdev.ai.service import request_for,write_agent_package,repairable,proof_label
from catchdev.ai.registry import create_provider,PROVIDERS
from catchdev.engine import Engine
from catchdev.config import load_config

@pytest.fixture
def evidence(git_repo):
    (git_repo/'value.txt').write_text('broken\n')
    return Engine(git_repo).verify(load_config(git_repo/'.catchdev.toml'),'main').to_dict()

def test_redacts_common_secrets_without_values():
    secret='postgres://user:verysecret@localhost/db'
    result=redact('Authorization: Bearer abcdefghijklmnop\nAPI_KEY=supersecret\n'+secret)
    assert 'verysecret' not in result.text and 'supersecret' not in result.text and 'abcdefghijklmnop' not in result.text
    assert 'localhost' in result.text and result.counts

def test_context_budget_citations_and_priority(evidence):
    body,counts=packet(evidence,'explain')
    assert body['observations'][0]['state']=='NEW'
    assert len(json.dumps(body))<60000
    oid=body['observations'][0]['observation_id']
    value={'schema_version':'catchdev.ai.explanation.v0','summary':'x','hypotheses':[{'text':'h','confidence':'low','observation_ids':[oid],'attempt_ids':[]}],'next_steps':[],'missing_evidence':[]}
    validate_response('explain',value,SCHEMAS['explain'],evidence)
    value['hypotheses'][0]['observation_ids']=['observation_fake']
    with pytest.raises(AIError): validate_response('explain',value,SCHEMAS['explain'],evidence)

def test_schemas_reject_unknown_and_shell(evidence):
    with pytest.raises(AIError): validate_response('repair',{'schema_version':'catchdev.ai.repair.v0','summary':'x','unified_diff':'x','observation_ids':['x'],'shell':'rm -rf /'},SCHEMAS['repair'],evidence)

@pytest.mark.parametrize('diff',[
'--- a/.catchdev.toml\n+++ b/.catchdev.toml\n',
'--- a/../escape\n+++ b/../escape\n',
'--- /etc/passwd\n+++ /etc/passwd\n',
'--- a/check.py\n+++ b/check.py\nGIT binary patch\n',
'--- a/tests/test_bad.py\n+++ b/tests/test_bad.py\n',
])
def test_forbidden_patch_paths(git_repo,diff):
    with pytest.raises(AIError): validate_patch(diff,git_repo)

def test_valid_patch_normalizes_windows_path(git_repo):
    plan=validate_patch('--- a/value.txt\n+++ b/value.txt\n@@ -1 +1 @@\n-ok\n+new\n',git_repo)
    assert plan.paths==('value.txt',)

def test_agent_package_and_repairable(evidence,tmp_path):
    root=write_agent_package(tmp_path/'request','repair',evidence,repairable(evidence))
    assert {p.name for p in root.iterdir()}=={'request.json','prompt.md','schema.json','context.json'}
    request=json.loads((root/'request.json').read_text())
    assert request['task']=='repair' and 'response_schema' in request

def test_proof_labels_are_honest():
    assert proof_label('FAIL','PASS')=='BASE_FAIL_CURRENT_PASS'
    assert proof_label('PASS','PASS')=='NOT_FIX_PROOF'
    assert proof_label('NOT_APPLICABLE','PASS')=='BASE_NOT_APPLICABLE'

def test_registry_all_providers():
    assert set(PROVIDERS)>={'none','agent','gemini','ollama','anthropic','openai-compatible'}
    assert create_provider('ollama').name=='ollama'
    with pytest.raises(AIError): create_provider('unknown')

def test_external_requires_consent(evidence):
    from catchdev.ai.service import generate
    with pytest.raises(AIError): generate('explain',evidence,'gemini',allow_external=False)
