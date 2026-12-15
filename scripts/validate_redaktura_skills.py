#!/usr/bin/env python3
"""Verify the pinned redaktura-skills source snapshot, not its editorial quality."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "libraries/ilyakhov/redaktura-skills"
UPSTREAM = MODULE / "upstream"
SKILLS = {"redaktura", "redpolitika", "statya", "post", "promo", "ux-copy"}

def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(f"blob {len(data)}\0".encode("ascii") + data).hexdigest()

def main() -> None:
    lock = json.loads((MODULE / "upstream-lock.json").read_text(encoding="utf-8"))
    if lock["schema_version"] != 1 or lock["license"] != "CC-BY-4.0":
        raise SystemExit("invalid source lock")
    expected = lock["files"]
    actual = {p.relative_to(UPSTREAM).as_posix(): p for p in UPSTREAM.rglob("*") if p.is_file()}
    if set(actual) != set(expected):
        raise SystemExit(f"source inventory mismatch: missing={sorted(set(expected)-set(actual))}, extra={sorted(set(actual)-set(expected))}")
    for name, path in actual.items():
        if path.is_symlink() or git_blob_sha(path.read_bytes()) != expected[name]:
            raise SystemExit(f"source blob mismatch: {name}")
    if not {"LICENSE", "README.md", *(f"{s}/SKILL.md" for s in SKILLS)} <= set(actual):
        raise SystemExit("incomplete module")
    print(f"redaktura-skills: {len(actual)} pinned source files, six skills; OK")

if __name__ == "__main__":
    main()
