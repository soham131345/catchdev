"""Stable failure and environment fingerprints with conservative normalization."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

_DURATION = re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s|sec|seconds|minutes)\b", re.I)
_HEX = re.compile(r"\b0x[0-9a-f]+\b", re.I)
_LONG_NUMBER = re.compile(r"\b\d{4,}\b")
_TEMP_PATH = re.compile(r"(?:/tmp/|/var/folders/|[A-Za-z]:\\(?:Temp|Users\\[^\\]+\\AppData\\Local\\Temp)\\)[^\s:'\"]+")
_LINE = re.compile(r"(?<=:line )\d+|(?<=, line )\d+", re.I)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_json(value: object) -> str:
    return sha256_text(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def normalize_message(text: str, cwd: str = "") -> str:
    """Remove ephemeral noise, not exception types or assertion semantics."""
    value = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if cwd:
        value = value.replace(str(Path(cwd).resolve()), "<workspace>")
    value = _TEMP_PATH.sub("<temp>", value)
    value = _DURATION.sub("<duration>", value)
    value = _HEX.sub("<address>", value)
    value = _LINE.sub("<line>", value)
    value = _LONG_NUMBER.sub("<large-number>", value)
    value = re.sub(r"[ \t]+", " ", value)
    return value[:12000]


def failure_fingerprint(check: str, subject: str, category: str, message: str,
                        location: str = "", cwd: str = "") -> str:
    # Line/column drift is deliberately excluded. The category and message stay in.
    normalized_location = location
    if normalized_location:
        normalized_location = re.sub(r":\d+(?::\d+)?$", "", normalized_location)
        if cwd:
            normalized_location = normalized_location.replace(str(Path(cwd).resolve()), "")
    payload = {
        "v": 0, "check": check, "subject": subject, "category": category,
        "message": normalize_message(message, cwd), "location": normalized_location,
    }
    return "fnv0:" + digest_json(payload)


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
