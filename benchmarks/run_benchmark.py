"""Small public smoke benchmark, not an accuracy claim. All denominators and unrun cases are reported."""
from __future__ import annotations
import json,time
from datetime import datetime,timezone
from pathlib import Path
from catchdev.ai.redaction import redact
from catchdev.ai.patch import validate_patch
from catchdev.ai.service import proof_label

def main(output: str="benchmarks/results.json"):
    started=time.monotonic(); cases=[]
    secrets=["Authorization: Bearer fake-token-1234567890","DATABASE_URL=postgres://user:fakepass@localhost/app"]
    for text in secrets:
        result=redact(text); cases.append({"case":"redaction","passed":"fake-token" not in result.text and "fakepass" not in result.text})
    forbidden=[".catchdev.toml",".github/workflows/ci.yml","../escape"]
    for path in forbidden:
        try: validate_patch(f"--- a/{path}\n+++ b/{path}\n"); passed=False
        except Exception: passed=True
        cases.append({"case":"forbidden_proposal_rejection","path":path,"passed":passed})
    cases.append({"case":"regression_test_proof","passed":proof_label("FAIL","PASS")=="BASE_FAIL_CURRENT_PASS"})
    passed=sum(c["passed"] for c in cases)
    result={"schema_version":"catchdev.benchmark.v0","created_at":datetime.now(timezone.utc).isoformat().replace("+00:00","Z"),"scope":"Deterministic zero-cost smoke fixtures only","provider":"none","model":None,"cost_usd":0,"metrics":{"total_cases":len(cases),"passed":passed,"failed":len(cases)-passed,"pass_rate":passed/len(cases),"redaction_false_negatives":len(cases)-passed,"runtime_seconds":round(time.monotonic()-started,4)},"cases":cases,"unrun":["Live Gemini quota and response compatibility","Live Ollama model quality and hardware matrix","Live Anthropic compatibility","Live OpenAI-compatible compatibility","General repair success rate across external repositories","Median AI attempts","Token counts for live models","Five external team release-candidate trials"],"limitations":"These deterministic fixtures do not establish general model accuracy or external product validity."}
    path=Path(output); path.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n"); print(json.dumps(result["metrics"],indent=2))
if __name__=="__main__": main()
