from __future__ import annotations
import jsonschema
from .contracts import AIError,INVALID_RESPONSE
from .context import observation_id,attempt_id
def validate_response(task: str,value: dict,schema: dict,evidence: dict|None=None) -> None:
    try: jsonschema.Draft202012Validator(schema).validate(value)
    except jsonschema.ValidationError as exc: raise AIError(INVALID_RESPONSE,f"AI response schema error: {exc.message}") from exc
    if evidence:
        obs={observation_id(c["check_id"],s["subject"]) for c in evidence.get("checks",[]) for s in c.get("states",[])}
        attempts={attempt_id(evidence["run_id"],c["check_id"],a["side"],a["number"]) for c in evidence.get("checks",[]) for a in c.get("attempts",[])}
        refs=[]
        if task=="explain": refs=value.get("hypotheses",[])
        elif task=="review": refs=value.get("findings",[])
        else: refs=[value]
        for ref in refs:
            bad=set(ref.get("observation_ids",[]))-obs
            bad_attempts=set(ref.get("attempt_ids",[]))-attempts
            if bad or bad_attempts: raise AIError(INVALID_RESPONSE,"AI cited nonexistent observation or attempt IDs")
