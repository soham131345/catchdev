import httpx,pytest
from catchdev.ai.providers.http import request_json
from catchdev.ai.contracts import AIError

def response(status,text=''):
    return httpx.Response(status,text=text,request=httpx.Request('POST','https://provider.invalid'))
def test_quota_no_paid_fallback(monkeypatch):
    monkeypatch.setattr(httpx,'request',lambda *a,**kw:response(429,'quota exhausted'))
    with pytest.raises(AIError) as e: request_json('POST','https://provider.invalid',headers={},payload={},timeout=1)
    assert e.value.kind=='QUOTA_EXHAUSTED' and not e.value.retryable
def test_redirect_refused(monkeypatch):
    monkeypatch.setattr(httpx,'request',lambda *a,**kw:response(302))
    with pytest.raises(AIError) as e: request_json('POST','https://provider.invalid',headers={},payload={},timeout=1)
    assert e.value.kind=='AUTH_FAILED'
def test_timeout_taxonomy(monkeypatch):
    def fail(*a,**kw): raise httpx.TimeoutException('timeout')
    monkeypatch.setattr(httpx,'request',fail)
    with pytest.raises(AIError) as e: request_json('POST','https://provider.invalid',headers={},payload={},timeout=1)
    assert e.value.kind=='TIMEOUT'
