#!/usr/bin/env python3
"""PreToolUse guard: blocks secrets, .env edits, and committing media/secrets."""
import json
import os
import re
import sys

data = json.load(sys.stdin)
tool = data.get("tool_name", "")
ti = data.get("tool_input", {}) or {}

SECRET = re.compile(
    r"(sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,}|"
    r"(api[_-]?key|secret|token|password)\s*[:=]\s*[\"'][^\"']{8,}[\"'])",
    re.I,
)
MEDIA = r"\.(jpe?g|png|bmp|wav|mp3|m4a|ogg|raw|yuv)\b"


def block(msg):
    print(f"BLOCKED: {msg}", file=sys.stderr)
    sys.exit(2)


if tool in ("Write", "Edit"):
    path = ti.get("file_path", "")
    name = os.path.basename(path)
    if name.startswith(".env") and name != ".env.example":
        block(f"{name} holds secrets. Edit it yourself; use .env.example for templates.")
    text = ti.get("content") or ti.get("new_string") or ""
    norm = path.replace("\\", "/")
    in_client = "/firmware/" in norm or "/frontend/" in norm or norm.startswith(("firmware/", "frontend/"))
    if in_client and SECRET.search(text):
        block("Possible API key/password in firmware or frontend. Keep secrets in backend env vars.")

if tool == "Bash":
    cmd = ti.get("command", "")
    if re.search(r"git\s+add\b", cmd) and (re.search(r"\.env(?!\.example)", cmd) or re.search(MEDIA, cmd, re.I)):
        block("Do not commit .env, images, or audio (privacy: no stored captures).")
    if re.search(r"git\s+add\s+(-A|--all|\.)", cmd):
        print("NOTE: verify no .env/images/audio are staged (git status).", file=sys.stderr)
    if re.search(r"rm\s+-rf\s+(/|~|\$HOME)(\s|$)", cmd):
        block("Destructive rm -rf on a root/home path.")

sys.exit(0)
