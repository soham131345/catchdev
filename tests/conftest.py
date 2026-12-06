from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(["git", *args], cwd=repo, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.fixture
def git_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "tests@catchdev.invalid")
    git(repo, "config", "user.name", "CatchDev Tests")
    (repo / "value.txt").write_text("ok\n", encoding="utf-8")
    (repo / "check.py").write_text(
        "from pathlib import Path\n"
        "raise SystemExit(0 if Path('value.txt').read_text().strip() == 'ok' else 1)\n",
        encoding="utf-8",
    )
    (repo / ".catchdev.toml").write_text(
        'version = 1\n[run]\nbase = "main"\n[checks.behavior]\n'
        'runner = "process"\ncommand = "python3 check.py"\n', encoding="utf-8"
    )
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    return repo
