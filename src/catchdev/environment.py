"""Explicit, secret-safe environment fingerprints and comparison validity."""
from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import sys
from pathlib import Path

from .config import Check, Config
from .fingerprints import digest_json, file_digest
from .gitops import DEFAULT_LOCKFILES
from .models import EnvironmentFingerprint


def _command_probe(command: str, cwd: Path, timeout: int = 15) -> str:
    try:
        proc = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
        text = (proc.stdout or proc.stderr).strip().splitlines()
        return f"exit={proc.returncode};{(text[0] if text else 'no output')[:300]}"
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"unavailable:{type(exc).__name__}"


def fingerprint_environment(side: str, cwd: Path, config: Config, check: Check) -> EnvironmentFingerprint:
    env_names = sorted(set(config.env + check.env))
    # Values are hashed, never copied into evidence. Unset and empty remain distinct.
    env = {
        name: "unset" if name not in os.environ else "sha256:" + hashlib.sha256(os.environ[name].encode()).hexdigest()
        for name in env_names
    }
    lockfiles: dict[str, str] = {}
    for name in sorted(set(config.lockfiles or DEFAULT_LOCKFILES)):
        path = cwd / name
        if path.is_file():
            lockfiles[name] = file_digest(path)
    tools = dict(config.tool_versions)
    tools.update(check.tool_versions)
    tools.setdefault("python", f"{sys.executable} --version")
    tool_results = {name: _command_probe(command, cwd) for name, command in sorted(tools.items())}
    services = {name: _command_probe(command, cwd, timeout=30) for name, command in sorted(check.services.items())}
    result = EnvironmentFingerprint(
        side=side, python=platform.python_version(), platform=platform.platform(),
        tools=tool_results, lockfiles=lockfiles, env=env, services=services,
        dependency_mode=config.dependency_mode,
    )
    result.digest = "env:" + digest_json({k: v for k, v in result.__dict__.items() if k not in {"digest", "side"}})
    return result


def comparison_validity(base: EnvironmentFingerprint | None,
                        current: EnvironmentFingerprint) -> str:
    if base is None:
        return "NOT_APPLICABLE"
    # Platform and tool probes are experimental variables. Lockfile differences are
    # declared under revision-deps; under same-deps they should have been overlaid.
    stable_keys = ("python", "platform", "tools", "env", "services")
    if any(getattr(base, key) != getattr(current, key) for key in stable_keys):
        return "UNCONFIRMED"
    if base.lockfiles != current.lockfiles:
        return "UNCONFIRMED" if current.dependency_mode == "same-deps" else "DECLARED_DIFFERENCES"
    return "MATCHED"
