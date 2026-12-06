import base64,json,time
from datetime import datetime,timezone,timedelta
import pytest
from catchdev.engine import Engine
from catchdev.config import load_config
from catchdev.history.sqlite_store import SQLiteStore
from catchdev.signing.ed25519 import generate_key,sign,verify,canonical
from catchdev.signing.gate import check_gate
from catchdev.team.policy import validate_policy,explain_policy
from catchdev.team.access import role_allowed
from catchdev.team.server import OIDCMiddleware,TeamApplication

def evidence(git_repo):
    return Engine(git_repo).verify(load_config(git_repo/'.catchdev.toml'),'main').to_dict()

def policy():
    return {'schema_version':'catchdev.policy.v0','policy_id':'org/default','required_checks':['behavior'],'allowed_outcomes':['PASS'],'retry_limits':{'maximum':3},'adapter_constraints':{},'exception_rules':{'allow_unknown':False},'evidence_retention':{'days':30},'ai_permissions':{'allow_external':False},'external_provider_policy':{'allowed_providers':[]},'signature_requirements':{'required':False}}

def test_history_store_compare_recurrent_unknown_and_retention(git_repo,tmp_path):
    store=SQLiteStore(tmp_path/'history.db'); (git_repo/'value.txt').write_text('broken\n'); a=evidence(git_repo); store.add_run(a)
    (git_repo/'value.txt').write_text('still broken\n'); b=evidence(git_repo); store.add_run(b)
    assert len(store.list_runs(repository='repo'))==2
    assert store.recurrent()
    (git_repo/'value.txt').write_text('ok\n'); c=evidence(git_repo); store.add_run(c)
    assert store.compare(a['run_id'],c['run_id'])['changes']
    store.db.execute("UPDATE observations SET outcome='UNKNOWN'"); assert store.unknown_causes()
    assert store.retention('2999-01-01')==3

def test_exception_lifecycle_and_audit(tmp_path):
    store=SQLiteStore(tmp_path/'h.db'); expires=(datetime.now(timezone.utc)+timedelta(days=1)).isoformat()
    eid=store.approve_exception('repo','unit','known risk',expires,'dev','lead')
    assert store.open_exceptions()[0]['requester']=='dev'
    store.revoke_exception(eid,'lead','fixed'); assert not store.open_exceptions()
    assert [x['event_type'] for x in store.audit(eid)]==['APPROVED','REVOKED']

def test_policy_validation_and_explanation():
    data=validate_policy(policy()); assert explain_policy(data)['policy_id']=='org/default'
    bad=policy(); del bad['required_checks']
    with pytest.raises(ValueError): validate_policy(bad)

def test_signature_and_one_byte_tamper(git_repo,tmp_path):
    e=evidence(git_repo); path=tmp_path/'e.json'; path.write_text(json.dumps(e))
    generate_key(tmp_path/'private.pem',tmp_path/'public.pem'); sign(path,tmp_path/'private.pem',tmp_path/'sig.json')
    assert verify(path,tmp_path/'sig.json',tmp_path/'public.pem')['valid']
    assert check_gate(path,signature=tmp_path/'sig.json',public_key=tmp_path/'public.pem',required_checks=['behavior'])['valid']
    e['run_id']='tampered'; path.write_text(json.dumps(e))
    with pytest.raises(ValueError): verify(path,tmp_path/'sig.json',tmp_path/'public.pem')

def test_role_contract():
    assert role_allowed({'roles':['approver']},'developer')
    assert not role_allowed({'roles':['viewer']},'policy_admin')

def jwt(key,claims):
    def enc(v): return base64.urlsafe_b64encode(json.dumps(v).encode()).rstrip(b'=').decode()
    head=enc({'alg':'EdDSA','typ':'JWT'}); body=enc(claims); signed=head+'.'+body
    sig=base64.urlsafe_b64encode(key.sign(signed.encode())).rstrip(b'=').decode()
    return signed+'.'+sig

def test_oidc_signature_claims_and_middleware(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    key=Ed25519PrivateKey.generate(); pub=tmp_path/'pub.pem'; pub.write_bytes(key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    mw=OIDCMiddleware(pub,'issuer','audience'); claims={'sub':'u1','iss':'issuer','aud':'audience','exp':time.time()+60,'roles':['viewer']}
    token=jwt(key,claims); assert mw.authenticate('Bearer '+token)['sub']=='u1'
    with pytest.raises(PermissionError): mw.authenticate('Bearer '+token+'x')
    claims['exp']=time.time()-1
    with pytest.raises(PermissionError): mw.authenticate('Bearer '+jwt(key,claims))

def test_dsse_intoto_round_trip(git_repo,tmp_path):
    from catchdev.signing.dsse import export_dsse,canonical,intoto_statement
    e=evidence(git_repo); source=tmp_path/'e.json'; source.write_text(json.dumps(e))
    out=export_dsse(source,tmp_path/'dsse.json'); envelope=json.loads((tmp_path/'dsse.json').read_text())
    payload=json.loads(base64.b64decode(envelope['payload']))
    assert payload==intoto_statement(e) and envelope['payloadType']=='application/vnd.in-toto+json'
