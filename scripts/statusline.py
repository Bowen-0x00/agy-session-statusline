#!/usr/bin/env python3
"""Zero-dependency Antigravity CLI (agy) statusLine renderer.

Reads the statusLine JSON payload from stdin and prints the active session's
conversation ID and transcript path so they can be shared across agents.
"""

import json
import os
import sys


def _is_truthy(name: str) -> bool:
    val = os.environ.get(name, "").strip().lower()
    return val not in ("", "0", "false", "no")


def _derive_full_transcript_path(transcript_path: str) -> str:
    base = os.path.basename(transcript_path)
    if base == "transcript.jsonl":
        return os.path.join(os.path.dirname(transcript_path), "transcript_full.jsonl")
    return ""


def render_statusline(data: dict) -> str:
    """Format statusLine output from parsed Antigravity payload."""
    no_color = _is_truthy("NO_COLOR") or _is_truthy("AGY_STATUSLINE_NO_COLOR")
    single_line = _is_truthy("AGY_STATUSLINE_SINGLE_LINE")
    show_full = _is_truthy("AGY_STATUSLINE_SHOW_FULL")

    dim = "" if no_color else "\033[2m"
    reset = "" if no_color else "\033[0m"

    cid = str(data.get("conversation_id") or data.get("session_id") or "").strip()
    transcript = str(data.get("transcript_path") or "").strip()

    if not cid:
        return f"{dim}ID:{reset} (new session)\n"

    if not transcript:
        transcript = os.path.join(
            os.path.expanduser("~"),
            ".gemini",
            "antigravity-cli",
            "brain",
            cid,
            ".system_generated",
            "logs",
            "transcript.jsonl",
        )

    parts = [
        f"{dim}ID:{reset} {cid}",
        f"{dim}Transcript:{reset} {transcript}",
    ]

    if show_full:
        full_path = _derive_full_transcript_path(transcript)
        if full_path:
            parts.append(f"{dim}Full:{reset} {full_path}")

    if single_line:
        return " | ".join(parts) + "\n"
    return "\n".join(parts) + "\n"


def main() -> None:
    """Entrypoint for agy statusLine command execution."""
    try:
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        data = {}

    if not isinstance(data, dict):
        data = {}

    sys.stdout.write(render_statusline(data))


if __name__ == "__main__":
    main()
