---
name: session-statusline-setup
description: >-
  Install, verify (doctor), or uninstall the agy-session-statusline custom
  statusLine in Antigravity CLI (~/.gemini/antigravity-cli/settings.json).
  Use when the user asks to set up, enable, verify, configure, or remove
  agy-session-statusline.
---

# AGY Session Statusline Setup

This skill configures `agy-session-statusline` in `~/.gemini/antigravity-cli/`
so Antigravity CLI stacks the current `ID` (`conversation_id`), signed-in
`Account` (`email`), launch `CWD` (`cwd`), and full `Transcript`
(`transcript.jsonl`) path underneath the built-in status bar.

## Instructions

1. Locate the installer script relative to this skill directory:
   `../../scripts/install.py` (relative to `skills/session-statusline-setup/`).

2. Choose the requested action:
   - **Install (default, stacked under default status bar)**:
     - On macOS / Linux / WSL:
       ```bash
       python3 "<plugin-root>/scripts/install.py" install
       ```
     - On Windows:
       ```powershell
       python "<plugin-root>\scripts\install.py" install
       ```
   - **Install replacing the default status bar** (if the user explicitly asks to replace instead of stack):
     Append `--replace`.
   - **Verify / diagnose**:
     Run `install.py doctor`.
   - **Uninstall**:
     Run `install.py uninstall`.

3. After running `install` or `uninstall`, tell the user to restart `agy` (or
   run `/statusline enable` in the active TUI session) if the status bar does
   not update immediately.
