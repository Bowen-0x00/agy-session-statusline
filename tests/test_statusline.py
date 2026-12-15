import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import install  # noqa: E402
import statusline  # noqa: E402


class TestStatuslineRenderer(unittest.TestCase):
    def setUp(self) -> None:
        self._orig_env = os.environ.copy()
        for key in (
            "NO_COLOR",
            "AGY_STATUSLINE_NO_COLOR",
            "AGY_STATUSLINE_SINGLE_LINE",
            "AGY_STATUSLINE_SHOW_FULL",
            "AGY_AS_EMAIL",
            "AGY_AS_ACCOUNT",
        ):
            os.environ.pop(key, None)

    def tearDown(self) -> None:
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_full_payload_with_cjk_and_windows_path(self) -> None:
        os.environ["NO_COLOR"] = "1"
        payload = {
            "conversation_id": "9cdb7034-5435-4f9d-9dc5-95f0a42eacae",
            "conversation_title": "中文会话标题测试",
            "transcript_path": r"C:\Users\Bowen\.gemini\antigravity-cli\brain\9cdb7034-5435-4f9d-9dc5-95f0a42eacae\.system_generated\logs\transcript.jsonl",
        }
        out = statusline.render_statusline(payload)
        self.assertEqual(
            out,
            "ID: 9cdb7034-5435-4f9d-9dc5-95f0a42eacae\n"
            r"Transcript: C:\Users\Bowen\.gemini\antigravity-cli\brain\9cdb7034-5435-4f9d-9dc5-95f0a42eacae\.system_generated\logs\transcript.jsonl"
            + "\n",
        )

    def test_session_id_fallback_synthesizes_transcript(self) -> None:
        os.environ["NO_COLOR"] = "1"
        out = statusline.render_statusline({"session_id": "abc-123"})
        expected_suffix = os.path.join(
            ".gemini",
            "antigravity-cli",
            "brain",
            "abc-123",
            ".system_generated",
            "logs",
            "transcript.jsonl",
        )
        self.assertIn("ID: abc-123\n", out)
        self.assertIn(expected_suffix, out)

    def test_empty_cid_renders_new_session(self) -> None:
        os.environ["NO_COLOR"] = "1"
        self.assertEqual(statusline.render_statusline({"conversation_id": ""}), "ID: (new session)\n")
        self.assertEqual(statusline.render_statusline({}), "ID: (new session)\n")

    def test_single_line_and_show_full(self) -> None:
        os.environ["AGY_STATUSLINE_NO_COLOR"] = "1"
        os.environ["AGY_STATUSLINE_SINGLE_LINE"] = "1"
        os.environ["AGY_STATUSLINE_SHOW_FULL"] = "1"
        out = statusline.render_statusline(
            {
                "conversation_id": "id-1",
                "transcript_path": "/tmp/brain/id-1/.system_generated/logs/transcript.jsonl",
            }
        )
        self.assertEqual(
            out,
            "ID: id-1 | Transcript: /tmp/brain/id-1/.system_generated/logs/transcript.jsonl | Full: "
            + os.path.join("/tmp/brain/id-1/.system_generated/logs", "transcript_full.jsonl")
            + "\n",
        )

    def test_ansi_codes_enabled_by_default(self) -> None:
        out = statusline.render_statusline({"conversation_id": ""})
        self.assertIn("\033[2mID:\033[0m (new session)\n", out)

    def test_cli_handles_malformed_and_empty_stdin(self) -> None:
        script_path = str(SCRIPTS_DIR / "statusline.py")
        for raw in (b"", b"{not json", "[\"array\"]".encode("utf-8")):
            proc = subprocess.run(
                [sys.executable, script_path],
                input=raw,
                capture_output=True,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertIn(b"(new session)", proc.stdout)

    def test_rewrites_buggy_legacy_antigravity_path_when_cli_transcript_exists(self) -> None:
        os.environ["NO_COLOR"] = "1"
        os.environ["AGY_STATUSLINE_SHOW_FULL"] = "1"
        cid = "f0307f19-b0f9-4012-816b-ff2fe70b2189"
        with tempfile.TemporaryDirectory() as tmp:
            gemini_dir = Path(tmp) / ".gemini"
            real_transcript = (
                gemini_dir
                / "antigravity-cli"
                / "brain"
                / cid
                / ".system_generated"
                / "logs"
                / "transcript.jsonl"
            )
            real_transcript.parent.mkdir(parents=True, exist_ok=True)
            real_transcript.write_text("{}\n", encoding="utf-8")

            buggy_transcript = (
                gemini_dir
                / "antigravity"
                / "brain"
                / cid
                / ".system_generated"
                / "logs"
                / "transcript.jsonl"
            )
            out = statusline.render_statusline(
                {"conversation_id": cid, "transcript_path": str(buggy_transcript)}
            )
            self.assertIn(f"Transcript: {real_transcript}\n", out)
            self.assertIn(
                f"Full: {real_transcript.with_name('transcript_full.jsonl')}\n", out
            )

    def test_rewrites_buggy_legacy_path_before_transcript_flush_when_cli_dir_exists(self) -> None:
        os.environ["NO_COLOR"] = "1"
        cid = "00000000-0000-0000-0000-000000000001"
        with tempfile.TemporaryDirectory() as tmp:
            gemini_dir = Path(tmp) / ".gemini"
            (gemini_dir / "antigravity-cli").mkdir(parents=True, exist_ok=True)

            buggy_posix = (
                f"{tmp.replace(os.sep, '/')}/.gemini/antigravity/brain/{cid}"
                "/.system_generated/logs/transcript.jsonl"
            )
            expected_posix = (
                f"{tmp.replace(os.sep, '/')}/.gemini/antigravity-cli/brain/{cid}"
                "/.system_generated/logs/transcript.jsonl"
            )
            out = statusline.render_statusline(
                {"conversation_id": cid, "transcript_path": buggy_posix}
            )
            self.assertIn(f"Transcript: {expected_posix}\n", out)

    def test_keeps_legacy_path_if_file_actually_exists_there(self) -> None:
        os.environ["NO_COLOR"] = "1"
        cid = "11111111-1111-1111-1111-111111111111"
        with tempfile.TemporaryDirectory() as tmp:
            gemini_dir = Path(tmp) / ".gemini"
            (gemini_dir / "antigravity-cli").mkdir(parents=True, exist_ok=True)
            existing_legacy = (
                gemini_dir
                / "antigravity"
                / "brain"
                / cid
                / ".system_generated"
                / "logs"
                / "transcript.jsonl"
            )
            existing_legacy.parent.mkdir(parents=True, exist_ok=True)
            existing_legacy.write_text("{}\n", encoding="utf-8")

            out = statusline.render_statusline(
                {"conversation_id": cid, "transcript_path": str(existing_legacy)}
            )
            self.assertIn(f"Transcript: {existing_legacy}\n", out)

    def test_renders_account_and_cwd_in_active_and_new_sessions(self) -> None:
        os.environ["NO_COLOR"] = "1"
        active = statusline.render_statusline(
            {
                "conversation_id": "cid-42",
                "email": "alice@example.com",
                "cwd": "/work/project-a",
                "workspace": {"current_dir": "/work/other", "project_dir": "/work"},
                "transcript_path": "/tmp/brain/cid-42/.system_generated/logs/transcript.jsonl",
            }
        )
        self.assertEqual(
            active,
            "ID: cid-42 | Account: alice@example.com\n"
            "CWD: /work/project-a\n"
            "Transcript: /tmp/brain/cid-42/.system_generated/logs/transcript.jsonl\n",
        )

        new_sess = statusline.render_statusline(
            {
                "conversation_id": "",
                "email": "alice@example.com",
                "cwd": "/work/project-a",
            }
        )
        self.assertEqual(
            new_sess,
            "ID: (new session) | Account: alice@example.com\n"
            "CWD: /work/project-a\n",
        )

    def test_cwd_falls_back_to_workspace_and_account_falls_back_to_agy_as_env(self) -> None:
        os.environ["NO_COLOR"] = "1"
        os.environ["AGY_AS_EMAIL"] = "env-user@example.com"
        out = statusline.render_statusline(
            {
                "conversation_id": "",
                "workspace": {"current_dir": "/repo/sub", "project_dir": "/repo"},
            }
        )
        self.assertEqual(
            out,
            "ID: (new session) | Account: env-user@example.com\n"
            "CWD: /repo/sub\n",
        )

        # Payload email must override AGY_AS_EMAIL if account switched in-session
        overridden = statusline.render_statusline(
            {
                "conversation_id": "",
                "email": "switched@example.com",
                "workspace": {"project_dir": "/repo"},
            }
        )
        self.assertEqual(
            overridden,
            "ID: (new session) | Account: switched@example.com\n"
            "CWD: /repo\n",
        )

    def test_single_line_includes_account_cwd_transcript_and_full(self) -> None:
        os.environ["AGY_STATUSLINE_NO_COLOR"] = "1"
        os.environ["AGY_STATUSLINE_SINGLE_LINE"] = "1"
        os.environ["AGY_STATUSLINE_SHOW_FULL"] = "1"
        out = statusline.render_statusline(
            {
                "conversation_id": "id-2",
                "email": "bob@example.com",
                "cwd": "/work/a",
                "transcript_path": "/tmp/brain/id-2/.system_generated/logs/transcript.jsonl",
            }
        )
        self.assertEqual(
            out,
            "ID: id-2 | Account: bob@example.com | CWD: /work/a | "
            "Transcript: /tmp/brain/id-2/.system_generated/logs/transcript.jsonl | Full: "
            + os.path.join("/tmp/brain/id-2/.system_generated/logs", "transcript_full.jsonl")
            + "\n",
        )


class TestInstaller(unittest.TestCase):
    def test_install_doctor_replace_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp)
            settings_path = cfg_dir / "settings.json"
            settings_path.write_text(
                json.dumps({"colorScheme": "solarized dark", "agentMode": "auto"}, indent=2) + "\n",
                encoding="utf-8",
            )

            rc = install.main(["install", "--config-dir", str(cfg_dir)])
            self.assertEqual(rc, 0)

            self.assertTrue((cfg_dir / "statusline.py").is_file())
            backups = list(cfg_dir.glob("settings.json.bak.*"))
            self.assertEqual(len(backups), 1)

            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertEqual(settings["colorScheme"], "solarized dark")
            self.assertEqual(settings["agentMode"], "auto")
            self.assertTrue(settings["statusLine"]["stack_with_default"])
            self.assertIn("statusline.py", settings["statusLine"]["command"])

            self.assertEqual(install.main(["doctor", "--config-dir", str(cfg_dir)]), 0)

            rc_replace = install.main(["install", "--replace", "--no-test", "--config-dir", str(cfg_dir)])
            self.assertEqual(rc_replace, 0)
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertFalse(settings["statusLine"]["stack_with_default"])

            rc_uninstall = install.main(["uninstall", "--config-dir", str(cfg_dir)])
            self.assertEqual(rc_uninstall, 0)
            settings = json.loads(settings_path.read_text(encoding="utf-8"))
            self.assertNotIn("statusLine", settings)
            self.assertEqual(settings["colorScheme"], "solarized dark")
            self.assertFalse((cfg_dir / "statusline.py").exists())

    def test_doctor_verifies_legacy_path_rewrite_under_gemini_antigravity_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_dir = Path(tmp) / ".gemini" / "antigravity-cli"
            rc = install.main(["install", "--config-dir", str(cfg_dir)])
            self.assertEqual(rc, 0)
            self.assertEqual(install.main(["doctor", "--config-dir", str(cfg_dir)]), 0)


if __name__ == "__main__":
    unittest.main()
