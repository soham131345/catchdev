"""Scoped unified-diff validation and atomic application without a shell."""
from __future__ import annotations
import os,re,subprocess
from dataclasses import dataclass
from pathlib import Path,PurePosixPath
from .contracts import AIError,INVALID_RESPONSE
FORBIDDEN_EXACT={".catchdev.toml","catchdev.policy.json"}
FORBIDDEN_PARTS={".github",".git",".catchdev"}
FORBIDDEN_MARKERS=("catch-evidence.json","catch-report.md","evidence.json","signing-key",".pem")
PATH_RE=re.compile(r"^(?:---|\+\+\+) (.+)$")
@dataclass(frozen=True)
class PatchPlan:
    paths: tuple[str,...]
    diff: str

def normalize_path(raw: str) -> str:
    value=raw.strip().split("\t")[0]
    if value.startswith('"') and value.endswith('"'): value=value[1:-1]
    if value in {"/dev/null","dev/null"}: return value
    if value.startswith(("a/","b/")): value=value[2:]
    value=value.replace("\\","/")
    p=PurePosixPath(value)
    if not value or p.is_absolute() or ".." in p.parts or "\x00" in value or re.match(r"^[A-Za-z]:",value):
        raise AIError(INVALID_RESPONSE,f"Unsafe patch path: {raw}")
    return str(p)
def validate_patch(diff: str,repo: str|Path=".",allow_test_edits: bool=False,max_bytes: int=300000) -> PatchPlan:
    if not diff or len(diff.encode())>max_bytes: raise AIError(INVALID_RESPONSE,"Patch is empty or exceeds byte limit")
    if "GIT binary patch" in diff or "Binary files " in diff or "literal " in diff and "diff --git" in diff:
        raise AIError(INVALID_RESPONSE,"Binary patches are forbidden")
    paths=[]
    for line in diff.splitlines():
        match=PATH_RE.match(line)
        if match: paths.append(normalize_path(match.group(1)))
    unique=tuple(sorted({p for p in paths if p!="/dev/null"}))
    if not unique: raise AIError(INVALID_RESPONSE,"Patch contains no file paths")
    root=Path(repo).resolve()
    for rel in unique:
        p=PurePosixPath(rel); lowered=rel.lower()
        if p.name in FORBIDDEN_EXACT or any(part in FORBIDDEN_PARTS for part in p.parts) or any(m in lowered for m in FORBIDDEN_MARKERS):
            raise AIError(INVALID_RESPONSE,f"Patch touches forbidden path: {rel}")
        if not allow_test_edits and (p.parts[0] in {"test","tests"} or p.name.startswith("test_") or p.name.endswith(("_test.py",".spec.ts",".test.ts"))):
            raise AIError(INVALID_RESPONSE,"Test edits require explicit --allow-test-edits")
        candidate=root/rel
        try: candidate.resolve().relative_to(root)
        except ValueError as exc: raise AIError(INVALID_RESPONSE,f"Patch escapes repository: {rel}") from exc
        current=candidate
        while current!=root:
            if current.is_symlink(): raise AIError(INVALID_RESPONSE,f"Patch crosses symlink: {rel}")
            current=current.parent
        if candidate.exists() and candidate.stat().st_size>1_000_000: raise AIError(INVALID_RESPONSE,"Patch target exceeds file size limit")
    return PatchPlan(unique,diff if diff.endswith("\n") else diff+"\n")
def apply_patch(diff: str,repo: str|Path=".",allow_test_edits: bool=False) -> PatchPlan:
    plan=validate_patch(diff,repo,allow_test_edits); root=Path(repo)
    backups={p:((root/p).read_bytes() if (root/p).is_file() else None) for p in plan.paths}
    try:
        patch_bytes=plan.diff.encode("utf-8")
        check=subprocess.run(["git","apply","--check","--whitespace=error","-"],cwd=root,input=patch_bytes,capture_output=True)
        if check.returncode: raise AIError(INVALID_RESPONSE,"Patch does not apply cleanly: "+check.stderr.decode("utf-8",errors="replace")[:1000])
        applied=subprocess.run(["git","apply","--whitespace=error","-"],cwd=root,input=patch_bytes,capture_output=True)
        if applied.returncode: raise AIError(INVALID_RESPONSE,"Patch application failed: "+applied.stderr.decode("utf-8",errors="replace")[:1000])
        return plan
    except Exception:
        for rel,content in backups.items():
            path=root/rel
            if content is None: path.unlink(missing_ok=True)
            else: path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(content)
        raise
