import json
import httpx
import pytest
from catchdev.ai.contracts import AIRequest
from catchdev.ai.providers.openai_compatible import OpenAICompatibleProvider
from catchdev.ai.providers.anthropic import AnthropicProvider
from catchdev.ai.providers.gemini import GeminiProvider, serving_schema
from catchdev.ai.providers.ollama import OllamaProvider, generation_schema

def request(): return AIRequest('explain','system','user',{'type':'object'},'model')
def test_openai_mock(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','fake-test-key')
    def fake(*a,**kw): return {'choices':[{'message':{'content':'{"ok":true}'}}],'usage':{}},httpx.Response(200)
    monkeypatch.setattr('catchdev.ai.providers.openai_compatible.request_json',fake)
    assert OpenAICompatibleProvider().generate_json(request()).parsed_json=={'ok':True}
def test_anthropic_mock(monkeypatch):
    monkeypatch.setenv('ANTHROPIC_API_KEY','fake-test-key')
    monkeypatch.setattr('catchdev.ai.providers.anthropic.request_json',lambda *a,**kw:({'content':[{'type':'text','text':'{"ok":true}'}],'usage':{}},httpx.Response(200)))
    assert AnthropicProvider().generate_json(request()).parsed_json=={'ok':True}
def test_gemini_mock(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','fake-test-key')
    monkeypatch.setattr('catchdev.ai.providers.gemini.request_json',lambda *a,**kw:({'candidates':[{'content':{'parts':[{'text':'{"ok":true}' }]}}], 'usageMetadata':{}},httpx.Response(200)))
    assert GeminiProvider().generate_json(request()).parsed_json=={'ok':True}
def test_gemini_serving_schema_keeps_structure_but_drops_costly_bounds():
    original={'type':'object','additionalProperties':False,'properties':{'schema_version':{'const':'v0'},'items':{'type':'array','maxItems':30,'items':{'type':'string','maxLength':3000}}},'required':['schema_version','items']}
    served=serving_schema(original)
    assert served['additionalProperties'] is False
    assert served['properties']['schema_version']=={'const':'v0'}
    assert served['properties']['items']=={'type':'array','items':{'type':'string'}}
    assert original['properties']['items']['maxItems']==30
def test_ollama_uses_native_schema_grounded_chat(monkeypatch):
    captured={}
    schema={'type':'object','additionalProperties':False,'properties':{'schema_version':{'const':'v0'},'summary':{'type':'string','maxLength':4000}},'required':['schema_version','summary']}
    def fake(method,url,**kwargs):
        captured.update(method=method,url=url,**kwargs)
        return {'message':{'content':'{"schema_version":"v0","summary":"ok"}'},'prompt_eval_count':10,'eval_count':5},httpx.Response(200)
    monkeypatch.setattr('catchdev.ai.providers.ollama.request_json',fake)
    result=OllamaProvider().generate_json(AIRequest('explain','system','evidence',schema,'qwen2.5:1.5b',1024,300))
    assert result.provider=='ollama' and result.parsed_json['summary']=='ok'
    assert captured['url']=='http://localhost:11434/api/chat'
    payload=captured['payload']
    assert payload['stream'] is False and payload['think'] is False
    assert payload['format']['properties']['schema_version']=={'enum':['v0'],'type':'string'}
    assert 'maxLength' not in payload['format']['properties']['summary']
    assert 'JSON schema:' in payload['messages'][1]['content']
    assert result.input_tokens==10 and result.output_tokens==5
def test_keys_never_printed(monkeypatch,capsys):
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    from catchdev.ai.contracts import AIError
    with pytest.raises(AIError): OpenAICompatibleProvider().generate_json(request())
    assert 'key' not in capsys.readouterr().out.lower()
