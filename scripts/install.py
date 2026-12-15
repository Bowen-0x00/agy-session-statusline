#!/usr/bin/env python3
"""Cross-platform installer, diagnostics, and uninstaller for agy-session-statusline."""

import argparse
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

DEFAULT_RAW_URL = (
    "https://raw.githubusercontent.com/Bowen-0x00/agy-session-statusline/"
    "main/scripts/statusline.py"
)
DEFAULT_CONFIG_DIR = Path.home() / ".gemini" / "antigravity-cli"


def _quote_windows_arg(path_str: str) -> str:
    if " " in path_str or "\t" in path_str:
        return f'"{path_str}"'
    return path_str


def _resolve_script_source() -> bytes:
    """Load statusline.py from local repo or fetch from GitHub when piped."""
    if "__file__" in globals():
        candidate = Path(__file__).resolve().parent / "statusline.py"
        if candidate.is_file():
            raw = candidate.read_bytes()
            return raw.replace(b"\r\n", b"\n")

    with urllib.request.urlopen(DEFAULT_RAW_URL, timeout=15) as resp:
        raw = resp.read()
    return raw.replace(b"\r\n", b"\n")


def _atomic_write_json(path: Path, data: dict) -> None:
    tmp_path = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    content = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    tmp_path.write_text(content, encoding="utf-8")
    if os.name != "nt":
        os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, path)


def _backup_file(path: Path) -> Path | None:
    if not path.exists():
        return None
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.bak.{stamp}")
    counter = 1
    while backup.exists():
        backup = path.with_name(f"{path.name}.bak.{stamp}.{counter}")
        counter += 1
    shutil.copy2(path, backup)
    return backup


def _load_settings(settings_path: Path) -> dict:
    if not settings_path.exists():
        return {}
    raw = settings_path.read_text(encoding="utf-8")
    if not raw.strip():
        return {}
    loaded = json.loads(raw)
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected JSON object in {settings_path}")
    return loaded


def _build_command(dest_script: Path, config_dir: Path, python_path: str | None) -> str:
    if os.name == "nt":
        py_exe = python_path or sys.executable
        return f"{_quote_windows_arg(py_exe)} {_quote_windows_arg(str(dest_script))}"

    if config_dir.resolve() == DEFAULT_CONFIG_DIR.resolve():
        return "~/.gemini/antigravity-cli/statusline.py"
    return str(dest_script)


def run_doctor(config_dir: Path) -> int:
    """Verify settings.json and execute the configured statusLine command."""
    settings_path = config_dir / "settings.json"
    if not settings_path.is_file():
        print(f"ERROR: settings.json not found at {settings_path}", file=sys.stderr)
        return 1

    try:
        settings = _load_settings(settings_path)
    except Exception as exc:
        print(f"ERROR: Failed to parse {settings_path}: {exc}", file=sys.stderr)
        return 1

    sl = settings.get("statusLine")
    if not isinstance(sl, dict) or not sl.get("command"):
        print("ERROR: statusLine.command is not configured in settings.json", file=sys.stderr)
        return 1

    cmd = str(sl["command"])
    sample_cwd = str(config_dir)
    sample_transcript = (
        str(config_dir / "brain" / "12345678-abcd-ef01-2345-6789abcdef01" / ".system_generated" / "logs" / "transcript.jsonl")
    )
    cases = [
        (
            "full_payload",
            json.dumps(
                {
                    "conversation_id": "12345678-abcd-ef01-2345-6789abcdef01",
                    "conversation_title": "中文会话测试 / Doctor Check",
                    "email": "doctor@example.com",
                    "cwd": sample_cwd,
                    "transcript_path": sample_transcript,
                },
                ensure_ascii=False,
            ),
            [
                "ID: 12345678-abcd-ef01-2345-6789abcdef01",
                "Account: doctor@example.com",
                f"CWD: {sample_cwd}",
                f"Transcript: {sample_transcript}",
            ],
        ),
        (
            "empty_cid",
            json.dumps({"conversation_id": ""}),
            ["(new session)"],
        ),
        (
            "empty_stdin",
            "",
            ["(new session)"],
        ),
    ]
    if config_dir.name == "antigravity-cli" and config_dir.parent.name == ".gemini":
        buggy_transcript = str(
            config_dir.parent
            / "antigravity"
            / "brain"
            / "12345678-abcd-ef01-2345-6789abcdef01"
            / ".system_generated"
            / "logs"
            / "transcript.jsonl"
        )
        cases.append(
            (
                "legacy_app_dir_rewrite",
                json.dumps(
                    {
                        "conversation_id": "12345678-abcd-ef01-2345-6789abcdef01",
                        "transcript_path": buggy_transcript,
                    }
                ),
                [
                    "ID: 12345678-abcd-ef01-2345-6789abcdef01",
                    f"Transcript: {sample_transcript}",
                ],
            )
        )

    shell_prefix = ["cmd", "/c"] if os.name == "nt" else ["sh", "-c"]
    for name, payload, expected_tokens in cases:
        proc = subprocess.run(
            shell_prefix + [cmd],
            input=payload.encode("utf-8"),
            capture_output=True,
        )
        stdout = proc.stdout.decode("utf-8", errors="replace")
        plain_stdout = re.sub(r"\x1b\[[0-9;]*m", "", stdout)
        stderr = proc.stderr.decode("utf-8", errors="replace")
        if proc.returncode != 0:
            print(f"FAIL [{name}]: exit={proc.returncode} stderr={stderr}", file=sys.stderr)
            return 1
        for token in expected_tokens:
            if token not in plain_stdout:
                print(
                    f"FAIL [{name}]: missing {token!r} in stdout={stdout!r}",
                    file=sys.stderr,
                )
                return 1
        print(f"PASS [{name}]: exit=0")

    print(f"OK: statusLine verified ({cmd})")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    config_dir = Path(args.config_dir).expanduser()
    config_dir.mkdir(parents=True, exist_ok=True)

    dest_script = config_dir / "statusline.py"
    script_bytes = _resolve_script_source()
    dest_script.write_bytes(script_bytes)
    if os.name != "nt":
        os.chmod(dest_script, 0o755)

    settings_path = config_dir / "settings.json"
    backup = _backup_file(settings_path)
    settings = _load_settings(settings_path)

    command = _build_command(dest_script, config_dir, args.python)
    settings["statusLine"] = {
        "type": "command",
        "command": command,
        "stack_with_default": not args.replace,
    }
    _atomic_write_json(settings_path, settings)

    print(f"Installed script: {dest_script}")
    if backup:
        print(f"Backed up settings: {backup}")
    print(f"Updated settings: {settings_path}")
    print(f"statusLine.command = {command}")
    print(f"statusLine.stack_with_default = {not args.replace}")

    if not args.no_test:
        return run_doctor(config_dir)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    config_dir = Path(args.config_dir).expanduser()
    return run_doctor(config_dir)


def cmd_uninstall(args: argparse.Namespace) -> int:
    config_dir = Path(args.config_dir).expanduser()
    settings_path = config_dir / "settings.json"
    dest_script = config_dir / "statusline.py"

    if settings_path.is_file():
        settings = _load_settings(settings_path)
        sl = settings.get("statusLine")
        should_remove = args.force or (
            isinstance(sl, dict) and "statusline.py" in str(sl.get("command", ""))
        )
        if "statusLine" in settings and should_remove:
            backup = _backup_file(settings_path)
            del settings["statusLine"]
            _atomic_write_json(settings_path, settings)
            if backup:
                print(f"Backed up settings: {backup}")
            print(f"Removed statusLine from {settings_path}")
        elif "statusLine" in settings:
            print(
                "Skipped removing statusLine (does not reference statusline.py; pass --force to remove)."
            )

    if not args.keep_script and dest_script.exists():
        dest_script.unlink()
        print(f"Removed script: {dest_script}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agy-session-statusline",
        description="Install, verify, or uninstall agy-session-statusline.",
    )
    sub = parser.add_subparsers(dest="subcommand")

    p_install = sub.add_parser("install", help="Install statusline.py and configure settings.json")
    p_install.add_argument(
        "--replace",
        action="store_true",
        help="Replace default statusLine instead of stacking underneath (stack_with_default=false)",
    )
    p_install.add_argument(
        "--config-dir",
        default=str(DEFAULT_CONFIG_DIR),
        help="Target Antigravity CLI config directory (default: ~/.gemini/antigravity-cli)",
    )
    p_install.add_argument(
        "--python",
        default=None,
        help="Explicit Python executable path for Windows settings.json command",
    )
    p_install.add_argument(
        "--no-test",
        action="store_true",
        help="Skip running doctor checks after install",
    )
    p_install.set_defaults(func=cmd_install)

    p_doctor = sub.add_parser("doctor", help="Verify statusline configuration and output")
    p_doctor.add_argument(
        "--config-dir",
        default=str(DEFAULT_CONFIG_DIR),
        help="Target Antigravity CLI config directory (default: ~/.gemini/antigravity-cli)",
    )
    p_doctor.set_defaults(func=cmd_doctor)

    p_uninstall = sub.add_parser("uninstall", help="Remove statusLine configuration and script")
    p_uninstall.add_argument(
        "--config-dir",
        default=str(DEFAULT_CONFIG_DIR),
        help="Target Antigravity CLI config directory (default: ~/.gemini/antigravity-cli)",
    )
    p_uninstall.add_argument(
        "--keep-script",
        action="store_true",
        help="Keep statusline.py on disk",
    )
    p_uninstall.add_argument(
        "--force",
        action="store_true",
        help="Remove statusLine from settings.json even if it points to another script",
    )
    p_uninstall.set_defaults(func=cmd_uninstall)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "subcommand", None):
        args = parser.parse_args(["install"])
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
