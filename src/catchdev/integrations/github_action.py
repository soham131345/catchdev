"""Action helpers: required status is derived only from deterministic exit codes."""
def status_for_exit(code: int) -> str:
    return "success" if code==0 else "failure" if code in {1,4} else "error"
