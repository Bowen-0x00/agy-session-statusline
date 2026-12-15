#!/usr/bin/env python3
"""Zero-dependency Antigravity CLI (agy) statusLine renderer.

Reads the statusLine JSON payload from stdin and prints the active session's
conversation ID, signed-in account, working directory, and transcript path.
"""

import json
import os
import re
import sys

_LEGACY_APP_DIR_RE = re.compile(r"([\\/]\.gemini[\\/])antigravity([\\/]brain[\\/])")


def _is_truthy(name: str) -> bool:
    val = os.environ.get(name, "").strip().lower()
    return val not in ("", "0", "false", "no")


def _resolve_cwd(data: dict) -> str:
    """Resolve the working directory where Antigravity CLI was launched."""
    cwd = str(data.get("cwd") or "").strip()
    if cwd:
        return cwd

    workspace = data.get("workspace")
    if isinstance(workspace, dict):
        for key in ("current_dir", "project_dir"):
            val = str(workspace.get(key) or "").strip()
            if val:
                return val
    return ""


def _resolve_account(data: dict) -> str:
    """Resolve the active signed-in account for this CLI process."""
    email = str(data.get("email") or "").strip()
    if email:
        return email

    for env_key in ("AGY_AS_EMAIL", "AGY_AS_ACCOUNT"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    return ""


def _resolve_transcript_path(cid: str, transcript: str) -> str:
    """Resolve the active CLI transcript path, correcting agy's upstream path bug.

    Antigravity CLI currently emits `<home>/.gemini/antigravity/brain/<cid>/...`
    in statusLine payloads even though CLI writes conversation transcripts under
    `<home>/.gemini/antigravity-cli/brain/<cid>/...`.
    """
    if not transcript:
        return os.path.join(
            os.path.expanduser("~"),
            ".gemini",
            "antigravity-cli",
            "brain",
            cid,
            ".system_generated",
            "logs",
            "transcript.jsonl",
        )

    expanded = os.path.expanduser(transcript)
    if os.path.exists(expanded):
        return transcript

    match = _LEGACY_APP_DIR_RE.search(transcript)
    if match:
        cli_transcript = _LEGACY_APP_DIR_RE.sub(
            r"\1antigravity-cli\2", transcript, count=1
        )
        cli_app_dir = transcript[: match.start()] + match.group(1) + "antigravity-cli"
        if os.path.exists(os.path.expanduser(cli_transcript)) or os.path.isdir(
            os.path.expanduser(cli_app_dir)
        ):
            return cli_transcript

    return transcript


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
    account = _resolve_account(data)
    cwd = _resolve_cwd(data)

    id_part = f"{dim}ID:{reset} {cid if cid else '(new session)'}"
    header_parts = [id_part]
    if account:
        header_parts.append(f"{dim}Account:{reset} {account}")

    lines = [" | ".join(header_parts)]
    if cwd:
        lines.append(f"{dim}CWD:{reset} {cwd}")

    if cid:
        transcript = _resolve_transcript_path(
            cid, str(data.get("transcript_path") or "").strip()
        )
        lines.append(f"{dim}Transcript:{reset} {transcript}")
        if show_full:
            full_path = _derive_full_transcript_path(transcript)
            if full_path:
                lines.append(f"{dim}Full:{reset} {full_path}")

    if single_line:
        return " | ".join(lines) + "\n"
    return "\n".join(lines) + "\n"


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
