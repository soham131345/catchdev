"""Application workflows joining finalized evidence to advisory providers."""
from __future__ import annotations
import json,os,shlex,subprocess
from pathlib import Path
from typing import Any
from .contracts import AIRequest,AIResponse,AIError,INVALID_RESPONSE,PROVIDER_ERROR
from .context import packet,observation_id
from .prompts import SYSTEM,PROMPT_VERSION
from .registry import create_provider
from .redaction import redact
from .schemas import SCHEMAS
from .validation import validate_response
from .artifacts import write_artifact
from .patch import apply_patch,validate_patch

def request_for(task: str,evidence: dict,model: str|None=None,selected: list[str]|None=None,repo: str|None=None) -> tuple[AIRequest,dict[str,int]]:
    body,counts=packet(evidence,task,selected,repo)
    text=json.dumps(body,indent=2,sort_keys=True)
    second=redact(text)
    for key,n in second.counts.items(): counts[key]=counts.get(key,0)+n
    return AIRequest(task,SYSTEM,second.text,SCHEMAS[task],model),counts

def generate(task: str,evidence: dict,provider_name: str,model: str|None=None,base_url: str|None=None,allow_external: bool=False,selected: list[str]|None=None) -> tuple[AIRequest,AIResponse,dict[str,int]]:
    if provider_name in {"gemini","anthropic","openai","openai-compatible"} and not allow_external:
        raise AIError(PROVIDER_ERROR,"External AI requires explicit ai.allow_external=true or --allow-external")
    provider=create_provider(provider_name,base_url); request,counts=request_for(task,evidence,model,selected=selected,repo=".")
    try: response=provider.generate_json(request); validate_response(task,response.parsed_json,request.response_schema,evidence)
    except AIError as exc:
        if exc.retryable:
            response=provider.generate_json(request)
            try: validate_response(task,response.parsed_json,request.response_schema,evidence); return request,response,counts
            except AIError: pass
        if exc.kind!=INVALID_RESPONSE: raise
        correction=AIRequest(task,request.system_prompt,request.user_prompt+"\nCorrection request. Previous response failed validation: "+str(exc)+"\nReturn corrected JSON only. No new repository context is available.",request.response_schema,request.model,request.max_output_tokens,request.timeout_seconds,request.temperature)
        response=provider.generate_json(correction); validate_response(task,response.parsed_json,request.response_schema,evidence)
    return request,response,counts

def write_agent_package(directory: str|Path,task: str,evidence: dict,selected: list[str]|None=None) -> Path:
    request,counts=request_for(task,evidence,selected=selected)
    root=Path(directory); root.mkdir(parents=True,exist_ok=True)
    (root/"request.json").write_text(json.dumps({"task":task,"system_prompt":request.system_prompt,"user_prompt":request.user_prompt,"response_schema":request.response_schema,"prompt_template_version":PROMPT_VERSION,"redactions":counts},indent=2,sort_keys=True)+"\n")
    (root/"prompt.md").write_text("# CatchDev advisory request\n\n"+request.system_prompt+"\n\n## Untrusted evidence packet\n\n```json\n"+request.user_prompt+"\n```\n")
    (root/"schema.json").write_text(json.dumps(request.response_schema,indent=2,sort_keys=True)+"\n")
    (root/"context.json").write_text(request.user_prompt+"\n")
    return root

def repairable(evidence: dict) -> list[str]:
    return [observation_id(c["check_id"],s["subject"]) for c in evidence.get("checks",[]) for s in c.get("states",[]) if s.get("state") in {"NEW","CHANGED"}]

def accept_repair(evidence: dict,proposal_path: str|Path,repo: str|Path,allow_test_edits: bool=False,approved: bool=False) -> dict:
    try: proposal=json.loads(Path(proposal_path).read_text())
    except (OSError,json.JSONDecodeError) as exc: raise AIError(INVALID_RESPONSE,"Cannot read proposal JSON") from exc
    validate_response("repair",proposal,SCHEMAS["repair"],evidence)
    if set(proposal["observation_ids"])-set(repairable(evidence)): raise AIError(INVALID_RESPONSE,"Repair references non-repairable observations")
    validate_patch(proposal["unified_diff"],repo,allow_test_edits)
    if not approved: return {"status":"AWAITING_APPROVAL","paths":list(validate_patch(proposal["unified_diff"],repo,allow_test_edits).paths)}
    paths=apply_patch(proposal["unified_diff"],repo,allow_test_edits).paths
    return {"status":"APPLIED","paths":list(paths),"required_next":"Run catch verify again from a clean current snapshot"}

def proof_label(base: str,current: str) -> str:
    if base=="FAIL" and current=="PASS": return "BASE_FAIL_CURRENT_PASS"
    if base=="PASS" and current=="PASS": return "NOT_FIX_PROOF"
    if base=="NOT_APPLICABLE": return "BASE_NOT_APPLICABLE"
    return "INCONCLUSIVE"

def discover(root: str|Path=".") -> dict[str,Any]:
    root=Path(root); found=[]
    names=["pyproject.toml","package.json","Cargo.toml","go.mod","pom.xml","build.gradle","Makefile"]
    for name in names:
        p=root/name
        if p.is_file() and p.stat().st_size<200000: found.append({"path":name,"excerpt":redact(p.read_text(errors="replace")[:12000]).text})
    workflows=[]
    for p in sorted((root/".github/workflows").glob("*.yml"))[:5]: workflows.append({"path":str(p.relative_to(root)),"excerpt":redact(p.read_text(errors="replace")[:8000]).text})
    return {"manifests":found,"workflows":workflows,"note":"Discovery data is untrusted. Generated commands require human approval."}
