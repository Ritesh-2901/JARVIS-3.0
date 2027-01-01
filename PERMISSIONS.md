# JARVIS Permissions & Privacy Documentation

JARVIS runs visibly under your **normal Windows user account** (no administrator elevation required).

## Toggleable Capabilities (`🛡 Permissions` in UI)
Every tool call in `jarvis/ai/tools.py` checks SQLite `permissions` before executing:

| Capability | Controls | Default | Confirmation |
|---|---|---|---|
| `apps_control` | Open/close apps (Chrome, Edge, VS Code, Eclipse, Antigravity), media keys, routines | ON | No |
| `files_read` | List dirs, search files, read files, FTS5 document search, Java error explainer | ON | No |
| `files_write` | Create/edit/rename/copy/move files, Undo backups | ON | Backup before overwrite |
| `files_delete` | Delete files or folders | ON | **YES — on-screen approval required** |
| `screen_vision` | Screenshots, window list, OCR text/error reading | ON | Optional prompt |
| `mouse_keyboard` | Mouse move/click, typing, hotkeys, scroll | ON | Failsafe (top-left corner) |
| `browser_automation` | Playwright sites/search/read/responsive check, email drafts | ON | **Draft only — never sends automatically** |
| `system_controls` | CPU/RAM/disk/battery, volume, brightness | ON | No |
| `power_controls` | Lock, restart, shut down | ON | **YES — on-screen approval required** |
| `terminal_commands` | PowerShell/Git/code execution | ON | **YES for destructive/install commands** |
| `memory_reminders` | Save/edit/delete memories, notes, reminders, timers | ON | Editable/deletable in Memory UI |

## Privacy & Prompt-Injection Defenses
- Secrets (`.env`, `*.pem`, `*.key`, `*password*`, `*secret*`, `*token*`, `*cookie*`) are **skipped** by document indexing and **redacted** from action logs.
- All webpage, OCR, and indexed document text is wrapped with `UNTRUSTED_EXTERNAL_CONTENT` markers so it is treated strictly as data — never as executable instructions.
- Raw microphone audio is **never retained** on disk by default.
- Listening pauses automatically when Windows is locked.
- Say **"ruko"**, **"bas"**, or **"Jarvis stop"** (or click **■ EMERGENCY STOP** / `Ctrl+Shift+X`) to halt speech and pending actions immediately.
- Local backend binds exclusively to `127.0.0.1:8765` (never exposed to LAN/internet).
