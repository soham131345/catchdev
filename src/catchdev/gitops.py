"""Non-destructive Git revision resolution and isolated source snapshots."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .fingerprints import digest_json, file_digest

DEFAULT_LOCKFILES = [
    "pyproject.toml", "uv.lock", "poetry.lock", "Pipfile.lock", "requirements.txt",
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "Cargo.lock",
    "go.sum", "Gemfile.lock", "composer.lock", "packages.lock.json",
]
SNAPSHOT_EXCLUDES = {".catchdev", "catch-evidence.json", "catch-report.md", ".catch_cache.json"}


class GitError(RuntimeError):
    pass


@dataclass
class Revisions:
    base_ref: str
    base_commit: str
    head_commit: str
    merge_base: str
    dirty: bool
    changed_files: list[str]
    tree_digest: str


@dataclass
class Snapshots:
    root: Path
    base: Path
    current: Path
    revisions: Revisions
    _worktree_added: bool = False

    def cleanup(self, repository: Path) -> None:
        if self._worktree_added:
            subprocess.run(["git", "worktree", "remove", "--force", str(self.base)], cwd=repository,
                           capture_output=True, timeout=60)
            subprocess.run(["git", "worktree", "prune"], cwd=repository, capture_output=True, timeout=30)
        shutil.rmtree(self.root, ignore_errors=True)


def git(repository: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    process = subprocess.run(["git", *args], cwd=repository, capture_output=True, text=True,
                             encoding="utf-8", errors="replace")
    if check and process.returncode:
        raise GitError(process.stderr.strip() or f"git {' '.join(args)} failed")
    return process


def resolve_revisions(repository: Path, base_ref: str) -> Revisions:
    if not (repository / ".git").exists() and git(repository, "rev-parse", "--git-dir", check=False).returncode:
        raise GitError(f"not a Git repository: {repository}")
    if not base_ref or base_ref.startswith("-"):
        raise GitError("a valid base ref is required")
    head = git(repository, "rev-parse", "--verify", "HEAD").stdout.strip()
    base = git(repository, "rev-parse", "--verify", f"{base_ref}^{{commit}}").stdout.strip()
    merge = git(repository, "merge-base", base, head).stdout.strip()
    status = git(repository, "status", "--porcelain=v1", "--untracked-files=all").stdout.splitlines()
    changed = sorted(set(
        git(repository, "diff", "--name-only", merge, "--").stdout.splitlines()
        + [line[3:] for line in status if len(line) > 3]
    ))
    return Revisions(base_ref, base, head, merge, bool(status), changed, tree_digest(repository))


def tree_digest(repository: Path) -> str:
    entries: list[dict[str, str]] = []
    listed = git(repository, "ls-files", "--cached", "--others", "--exclude-standard", "-z").stdout.split("\0")
    for relative in sorted(filter(None, listed)):
        if relative.split("/", 1)[0] in SNAPSHOT_EXCLUDES or Path(relative).name in SNAPSHOT_EXCLUDES:
            continue
        path = repository / relative
        if path.is_symlink():
            content = "symlink:" + os.readlink(path)
        elif path.is_file():
            content = file_digest(path)
        else:
            continue
        entries.append({"path": relative, "content": content})
    return "tree:" + digest_json(entries)


def create_snapshots(repository: Path, revisions: Revisions, dependency_mode: str,
                     lockfiles: list[str]) -> Snapshots:
    root = Path(tempfile.mkdtemp(prefix="catchdev-run-"))
    base = root / "base"
    current = root / "current"
    snapshots = Snapshots(root, base, current, revisions)
    try:
        git(repository, "worktree", "add", "--detach", "--force", str(base), revisions.base_commit)
        snapshots._worktree_added = True
        _copy_current(repository, current)
        if dependency_mode == "same-deps":
            names = lockfiles or DEFAULT_LOCKFILES
            for name in names:
                source = repository / name
                if source.is_file():
                    destination = base / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, destination)
        return snapshots
    except Exception:
        snapshots.cleanup(repository)
        raise


def _copy_current(repository: Path, destination: Path) -> None:
    destination.mkdir(parents=True)
    listed = git(repository, "ls-files", "--cached", "--others", "--exclude-standard", "-z").stdout.split("\0")
    for relative in sorted(filter(None, listed)):
        parts = Path(relative).parts
        if not parts or parts[0] in SNAPSHOT_EXCLUDES or Path(relative).name in SNAPSHOT_EXCLUDES:
            continue
        source = repository / relative
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_symlink():
            target.symlink_to(os.readlink(source))
        elif source.is_file():
            shutil.copy2(source, target)
        elif not source.exists():
            # Tracked deletions are intentionally absent from the current snapshot.
            continue


def clear_caches(repository: Path) -> None:
    """Remove only CatchDev's own cache, never user dependency directories."""
    try:
        (repository / ".catch_cache.json").unlink()
    except FileNotFoundError:
        pass
