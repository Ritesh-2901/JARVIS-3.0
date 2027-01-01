# J.A.R.V.I.S. 3.0 — Complete Architecture & Technology Guide (Hinglish)

Ye guide tumhare **JARVIS 3.0** project ke **har technology, har module, aur har engineering decision** ko simple Hinglish me samjhati hai — **kya hai, kya kaam karta hai, aur yahi kyu choose kiya (reason ke saath)**. College viva, project demo, ya interview me directly use kar sakte ho!

---

## 1. High-Level Architecture (System Kaise Kaam Karta Hai)

```mermaid
flowchart TD
    U["User (Voice / Text / Point)"] --> UI["PySide6 Desktop UI (main_window.py)"]
    UI -- "REST API + WebSocket (127.0.0.1:8765)" --> BE["FastAPI Backend (server.py)"]
    MIC["Microphone (sounddevice)"] --> STT["Speech-to-Text (stt.py)"]
    STT --> VM["Voice Manager (voice_manager.py)"]
    VM --> BE
    BE --> BR["AI Brain + Fast-Path Router (brain.py)"]
    BR -- "Simple cmds (<500ms)" --> LF["Local Fast Parser (local_fallback.py)"]
    BR -- "Complex / Hinglish / Multi-step" --> LLM["Gemini Flash Lite (OpenAI SDK)"]
    LF --> TR["Unified Tool Registry + Permissions (tools.py)"]
    LLM --> TR
    TR --> AUTO["Automation, Vision, QA, Preview Lab, Next-Gen"]
    TR --> DB["SQLite + FTS5 (data/jarvis.db)"]
    BE --> TTS["Single Locked Voice TTS (hi-IN-MadhurNeural)"]
    TTS --> SPK["Speaker"]
```

### Single-Command Launcher (`main.py` & `START-JARVIS.bat`) **kyu?**
- **Kya karta hai:** Ek click me FastAPI backend ko background thread me start karta hai aur saath me PySide6 desktop window kholta hai.
- **Yahi kyu:** Pehle 2 alag PowerShell windows (Backend + UI) chalani padti thi — agar ek band ho jaye to `WinError 10061` aa jata tha. Ab ek hi app hai, window band karte hi sab cleanly exit ho jata hai.

---

## 2. Har Technology — Kya Hai, Kaam Kya Hai, Aur Yahi Kyu?

| Technology | Kya Kaam Karti Hai | Yahi Kyu Choose Kiya (Reason) |
|---|---|---|
| **Python 3.12** | Poora backend, automation, AI, voice, aur UI glue code | Windows automation, AI SDKs, Playwright, aur PySide6 ka sabse best ecosystem Python me hai; beginners ke liye readable hai. |
| **PySide6 (Qt6)** | Futuristic Dark + Electric-Blue Desktop HUD, 60 FPS Arc Reactor, waveform, tray icon, overlays, dialogs | Web browser ke bina native Windows desktop window, system tray, transparent fullscreen selection overlay (`PointerSelectionOverlay`), aur smooth `QPainter` animations milte hain — Electron se bahut kam RAM khata hai! |
| **FastAPI + Uvicorn** | Local REST API (`127.0.0.1:8765`) + WebSocket live event hub | Async, fast, Pydantic schema validation built-in hai. WebSocket se UI ko real-time audio levels, CPU/RAM stats, tool progress, reminders, aur timers milte hain bina UI freeze hue. |
| **SQLite + WAL + FTS5** (`data/jarvis.db`) | Chats, command history, personal memories, reminders, routines, bookmarks, decision notes, permissions, frequent apps, audit logs, **aur document search index** | Zero separate server install! File-based database hai jo PC restart ke baad bhi 100% data safe rakhta hai. **WAL mode** se multi-thread read/write crash nahi hote. **FTS5** se instant offline full-text document search (RAG) milta hai. |
| **OpenAI Python SDK** (`openai`) | AI Brain connection (`brain.py`) | Sirf OpenAI hi nahi — **Google Gemini**, **Groq**, **OpenRouter**, aur **Ollama** sab OpenAI-compatible API support karte hain! Isliye ek hi SDK se provider 1 click me swap ho sakta hai. |
| **Google Gemini (`gemini-flash-lite-latest`)** | Cloud AI Brain (free tier) | Tumhare laptop me **3.8 GB RAM** hai — local Ollama LLM laptop ko freeze kar deta. Gemini free tier fast hai, Hinglish native samajhta hai, aur tool calling support karta hai. |
| **sounddevice** | Microphone audio capture + RMS voice activity detection | Windows par **PyAudio** install karna aksar compiler error deta hai. `sounddevice` bina pain ke install hota hai aur NumPy float arrays directly deta hai. |
| **SpeechRecognition (Google STT)** | Voice ko text me convert karna (`en-IN` / `hi-IN`) | Free hai, koi API key nahi lagti, aur Hinglish/Indian accent ko accurately pakadta hai. Local Whisper (`faster-whisper`) 3.8 GB RAM par heavy hota. |
| **edge-tts (`hi-IN-MadhurNeural`) + pygame** | AI reply ko natural human voice me bolna (TTS) | Free neural voice hai — robotic Windows voice se kahin zyada natural. **Single voice lock (`hi-IN-MadhurNeural`)** rakha hai taaki English/Hinglish/Hindi ke beech awaaz bar-bar badle na! `pyttsx3` sirf offline fallback ke liye hai. |
| **Playwright (`channel="chrome"`)** | Browser automation + `360/390/768/1440 px` responsive web testing | Real browser control (click, read, search, viewport overflow check) deta hai. **`channel="chrome"`** fallback lagaya taaki alag se 300 MB Chromium download kiye bina installed Chrome use ho sake. |
| **PyAutoGUI + pyperclip + mss + Pillow** | Mouse/keyboard control, clipboard Unicode/Hindi typing, screenshots | `pyperclip` se Hindi/Unicode text cleanly type hota hai; `mss` ultra-fast screenshots leta hai; `PyAutoGUI.FAILSAFE` safety ke liye mouse top-left corner pe le jaate hi abort kar deta hai. |
| **pycaw + comtypes + screen-brightness-control** | Real Windows volume/mute/brightness control | Windows Core Audio APIs ko directly control karte hain; virtual media keys (`ctypes`) se play/pause/next/prev bina extra library ke chalta hai. |
| **psutil** | Live CPU, RAM, Disk, Battery, Network speed, process monitor | Cross-platform, lightweight, exact system diagnostics (`Smart Resource Manager` & `Full System Doctor`). |
| **Win32 API (`ctypes` + `winreg`)** | Real OneDrive Desktop paths, active/open windows list, Windows lock detection, media keys | Zero external dependency! `winreg` se pata chalta hai ki real Desktop `OneDrive\Desktop` hai ya normal `Desktop`. `OpenInputDesktop` se Windows lock hote hi mic pause ho jata hai. |
| **Windows Built-in OCR (`Windows.Media.Ocr`)** | Screen par likhe errors/text ko padhna | Tesseract install na ho tab bhi Windows 10/11 ke built-in OCR se zero extra RAM/download me text nikal leta hai. |
| **httpx** | Async/sync HTTP client (UI → Backend, API Tester, Job URL scraper, Weather/Wikipedia) | `requests` se modern, timeout-safe, clean API. |
| **python-dotenv** | `.env` file se API key load karna | Secrets (API keys) ko code aur SQLite DB se **alag** rakhta hai — ZIP ya GitHub par kabhi leak na ho! |
| **Python stdlib (`ast`, `difflib`, `hashlib`, `zipfile`, `html.parser`, `xml.etree`)** | Python syntax scan, unified diff, SHA-256 concurrent-edit guard, DOCX reading, HTML check, ZIP builder | Zero extra dependency, 100% secure & ultra-fast! |

---

## 3. Folder-by-Folder Map (Har File Ka Kaam)

### Root Folder (`RA-ONE/`)
- **`main.py`** — Single-command launcher (Backend + UI ek saath).
- **`START-JARVIS.bat`** — 1-click daily launcher.
- **`SETUP-JARVIS.bat`** — 1-click first-time installer + hardware check.
- **`UNINSTALL-JARVIS.bat`** — Safe uninstall (personal data rakhne ya hatane ka choice deta hai).
- **`requirements.txt`** — Saari dependencies ki pinned list.
- **`.env`** — Secret API key config *(Git/ZIP se excluded)*.
- **`.gitignore`** — `.env`, `.venv/`, `data/`, `*.db`, `*.zip` ko accidentally Git push hone se rokta hai.
- **`.github/workflows/ci.yml`** — GitHub Actions CI automated test pipeline.
- **`sample_menu_project/`** — Real local HTML/CSS/JS navbar project (mobile overflow test ke liye).
- **`sample_routines.json`** — Sample Coding Mode, Study Mode, Portfolio Check routines.
- **`PERMISSIONS.md` / `LICENSE` / `README-HINGLISH.md` / `COMPLETE-GUIDE-HINGLISH.md`** — Documentation & MIT license.
- **`JARVIS-3.0-Project.zip`** — Clean shareable project ZIP (zero secrets, zero personal DB).

### `jarvis/` Core Modules
- **`config.py`** — Centralized runtime settings + `.env` loader.
- **`database.py`** — Thread-safe SQLite store (sessions, messages, history, memories, reminders, app usage, permissions, settings, audit logs).
- **`security.py`** — Emergency Stop controller, Confirmation Manager, `PERMISSION_CATALOG`, `redact_secrets()`, dangerous command regexes, aur `UNTRUSTED_EXTERNAL_CONTENT` prompt-injection wrapper.
- **`hardware_check.py`** — Laptop specs, audio devices (without device IDs), micro-benchmark, aur `Lite` / `Balanced` / `Advanced` profile advisor.

### `jarvis/ai/` (Dimaag)
- **`brain.py`** — Main AI orchestrator: **Fast-Path Router** (instant simple cmds `<500ms`) + Gemini/OpenAI multi-step tool-calling loop (preserves `thought_signature`!).
- **`tools.py`** — Unified registry of **50+ tools** + **permission enforcement** (toggle OFF = tool blocked!) + audit logging + app usage tracking.
- **`local_fallback.py`** — Hinglish/English/typo-tolerant offline command parser + multi-command chaining (`"chrome kholo aur youtube par..."`) + Iron Man banter.
- **`no_key_brain.py`** — Bina API key ke smart features: safe AST math solver, auto-memory learning, notes/to-dos, live free weather (`wttr.in`), live Wikipedia/DuckDuckGo Q&A.

### `jarvis/automation/` (Kaam Karne Wale Haath)
- **`computer.py`** — Apps launch/close (Chrome, Edge, VS Code, **Eclipse**, **Antigravity**, Notepad, Calc, Explorer, Spotify, Discord, plus dynamic fallback), media keys, mouse/keyboard, screenshots.
- **`files.py`** — **OneDrive-aware** file/folder CRUD + search + auto-backup before overwrite/delete + root-folder delete guard.
- **`system.py`** — CPU/RAM/Disk/Battery/Network stats, volume, brightness, lock/restart/shutdown.
- **`browser.py`** — Playwright navigation, tabs, Google/YouTube search, page reading, clicking, forms, downloads.
- **`developer.py`** — VS Code launcher, starter project generator (Python/FastAPI/Web/Node), PowerShell terminal, Python/JS runner, Git.
- **`vision.py`** — Win32 active/open window enumeration, OCR (Tesseract → Windows built-in OCR fallback), screen error explainer, safe email draft (`sent: False`).
- **`reminders.py`** — Natural Hinglish/English time parser (`"kal subah 8 baje"`, `"10 minute baad"`) + SQLite scheduler.
- **`undo.py`** — Timestamped file/folder backups (`data/backups/`) + 1-click Undo restore.
- **`docs_rag.py`** — SQLite **FTS5** local document search (PDF/DOCX/TXT/MD/Java/HTML/CSS/JS), secret skipping, citations, revoke folder.
- **`workflows.py`** — Countdown timers, Java error explainer, Study Mode source-grounded Q&A, Playwright desktop/mobile responsive checker.
- **`routines.py`** — Plain-language Hinglish/English routine parser (`"Jab main study mode bolun..."`) + dry-run preview + SQLite store.
- **`preview_lab.py`** — **Sandbox Preview Studio engine** (`Original` / `A` / `B` / `C`), tagged CSS patches (`layout`, `animation`, `font_size`), SHA-256 concurrent-edit guard, unified diff, multi-width Playwright check (`360/390/768/1440 px`), **Selective Undo** (`"Sirf animation wapas karo"`).
- **`project_memory.py`** — Project bookmarks (file change detection), decision notes (remembers reasons vs "no record"), expiring file watchers (fire once then stop), named regression checks.
- **`interactive_tools.py`** — Java `for`-loop verified trace stepper, transparent INR website cost calculator, read-only **`Guide Me`** mode (`auto_clicked: False`).
- **`bug_patcher.py`** — Java & Python bug explainer + minimal auto-patch + unified diff + backup-safe 1-click apply.
- **`resume_matcher.py`** — Resume (`.pdf`/`.docx`/`.txt`) vs Job Description / public URL scraper → match score %, missing skills, Hinglish tips, tailored cover letter draft.
- **`universal_scanner.py`** — **14+ language** code scanner (real `ast`, `json`, `HTMLParser`, `node --check`, `javac`, `gcc`/`g++` + secret leak redaction) + **Full System Health Doctor** (Score `/100`, RAM hogs, runtimes, DB integrity).
- **`qa_devops.py`** — REST API tester (status/body/latency), auto test-suite runner (`pytest`/`unittest`/`npm`/`mvn`/`gradle`), Production Readiness Audit (`/100`), log root-cause analyzer, GitHub Actions CI YAML generator.

### `jarvis/nextgen/` (15 Next-Gen Features + 7-Agent Studio)
- **`multi_agent.py`** — **7-Agent Website Builder** (PM → Research → Designer → Developer → Tester → Reviewer → Teacher + ZIP).
- **`personality_debate.py`** — **#4 AI Personality** (`professional`, `funny`, `teacher`, `coding_partner`), **#9 Client Simulator**, **#12 Hindi↔English Translator**, **#13 AI Debate Mode**.
- **`vision_gestures.py`** — **#1 Hand Gesture Control**, **#2 Air Mouse** (landmark math; optional `opencv-python` + `mediapipe`), **#5 Camera Object Recognition**, **#6 Digital Whiteboard** (wireframe → HTML/CSS).
- **`studio_extras.py`** — **#7 Java Stack/Heap Visualizer SVG**, **#8 Mobile Pairing PIN**, **#10 Auto Demo Creator (SRT + storyboard)**, **#11 Smart Resource Manager**, **#14 Personal Knowledge Graph SVG**, **#15 Smart Home Webhook / Mock Controller**.

### `jarvis/voice/` (Awaaz)
- **`stt.py`** — `sounddevice` recording with `_mic_lock` + soft hold threshold (`0.48×`) + fast Google STT (skips `whisper-1` on Gemini keys!).
- **`tts.py`** — Locked single neural voice (`hi-IN-MadhurNeural`), retry before fallback, instant barge-in stop, audio level pulse.
- **`voice_manager.py`** — `"Hey Jarvis"` wake word, continuous mode, PTT (`_ptt_active` pauses loop cleanly), instant voice stop (`"ruko"`, `"bas"`, `"stop"`, `"Jarvis stop"`), Windows lock pause.

### `jarvis/backend/` & `jarvis/ui/`
- **`backend/server.py`** — FastAPI REST endpoints + WebSocket hub + background stats/reminder loop + startup greeting + localhost-only binding (`127.0.0.1:8765`).
- **`ui/theme.py`** — Dark & Electric-Blue accessible theme.
- **`ui/core_widget.py` / `waveform_widget.py` / `dashboard_widgets.py`** — 60 FPS Arc Reactor, waveform, chat bubbles, live CPU/RAM/Disk/Battery bars, HUD clock.
- **`ui/main_window.py`** — Main HUD + **`QSystemTrayIcon`** + shortcuts (`Ctrl+M`, `Ctrl+Shift+P`, `Ctrl+Shift+X`, `Esc`).
- **`ui/settings_dialog.py`** — Provider presets (Gemini/Groq/OpenAI/OpenRouter/Ollama), voice/mic settings, delete-popup toggle, `Enter = Save`.
- **`ui/permissions_dialog.py`** — Toggle every capability ON/OFF live.
- **`ui/memory_dialog.py`** — Memories, Reminders & Frequent Apps CRUD.
- **`ui/routines_dialog.py`** — Teach a routine (plain Hinglish dry-run preview + save/run/delete).
- **`ui/pointer_overlay.py`** — Fullscreen drag-select region overlay (`Ctrl+Shift+P`).
- **`ui/preview_studio_dialog.py`** — Original/A/B/C studio, Text-Size Slider, diff, Playwright 4-width check, Apply, Selective Undo.
- **`ui/ai_lab_dialog.py`** — 5-tab suite: Bug Auto-Patch, Resume Matcher, Universal Code Scanner, Full System Doctor, QA & DevOps.
- **`ui/nextgen_hub_dialog.py`** — 6-tab hub for all 15 Next-Gen features + live 3D rotating Hologram (`Holo3DWidget`).

---

## 4. Major Problems & Engineering Fixes (Viva / Interview Gold!)

1. **Gemini HTTP `400 INVALID_ARGUMENT` on Step 2 tool calls:**
   - **Wajah:** `brain.py` sirf `id/type/function` copy kar raha tha, jisse Gemini ka `extra_content.google.thought_signature` drop ho raha tha.
   - **Fix:** `tc.model_dump(exclude_none=True)` use kiya → multi-step tool calling 100% live chal gaya!
2. **Created folder Desktop par nahi dikhta tha (`"Ritesh"` bug):**
   - **Wajah:** OneDrive redirection ki wajah se real Desktop `C:\Users\Windows\OneDrive\Desktop` tha, par `Path.home() / "Desktop"` chhupe `C:\Users\Windows\Desktop` par likh raha tha.
   - **Fix:** `winreg` `User Shell Folders` se real paths padh kar legacy paths ko transparently redirect kiya.
3. **Mic button dabate hi band ho jata tha:**
   - **Wajah:** Background wake-word loop aur PTT button dono same time par Windows mic open kar rahe the + Gemini key ke saath `whisper-1` fail ho raha tha.
   - **Fix:** `_mic_lock` + `_ptt_active` mutex lagaya, aur Gemini URL hone par seedha fast Google STT route kiya.
4. **Settings `Enter` dabane par save nahi hota tha:**
   - **Wajah:** Qt `QDialog` me `Cancel` button pehle tha aur `Save Settings` par `setDefault(True)` nahi tha, to `Enter` se `Cancel` trigger ho raha tha.
   - **Fix:** `btn_save.setDefault(True)`, `btn_cancel.setAutoDefault(False)`, auto-selected preset + green saved key badge.
5. **"Kabhi koi bolta hai kabhi koi" (Voice switching):**
   - **Wajah:** `tts.py` British voice (`en-GB-RyanNeural`), Hindi voice (`hi-IN-MadhurNeural`), aur `pyttsx3` ke beech switch kar raha tha.
   - **Fix:** Single voice **`hi-IN-MadhurNeural`** lock + quick retry before fallback.
6. **Slow replies (6–10 sec for simple commands):**
   - **Wajah:** Simple `"time"` / `"RAM"` / `"chrome kholo"` bhi 50+ tool schemas ke saath cloud Gemini par ja rahe the + `1.9s` silence wait tha.
   - **Fix:** **Fast-Path Router** (`time` → **`94 ms`**, `system status` → **`466 ms`**), tighter silence wait (`1.15s` / `1.05s`), `+10%` speech rate.
7. **Concurrent edit overwrite & Selective Undo:**
   - **Wajah:** Agar user preview ke beech original file edit kar de to Apply use uda sakta tha.
   - **Fix:** SHA-256 baseline hash check (`conflict: True`) + tagged CSS blocks (`/* JARVIS-PATCH:<name>:start */`) taaki sirf `animation` undo karne se `layout`, `font_size`, aur user ke naye edits safe rahein!

---

## 5. Security & Safety Design (Kyu Important Hai)
- **Localhost only (`127.0.0.1:8765`):** Koi external laptop/network tumhara JARVIS access nahi kar sakta.
- **Standard Windows user account:** Admin privilege elevation nahi mangta.
- **Secrets isolated (`.env`):** API key SQLite, ZIP, aur Git se bahar rehti hai; logs me `redact_secrets()` mask lagata hai.
- **Prompt-injection shield (`UNTRUSTED_EXTERNAL_CONTENT`):** Webpages, OCR text, aur PDF passages ko strict data boundary me wrap kiya jata hai — unke andar likhi instructions JARVIS execute nahi karta.
- **Permission enforcement:** `🛡 Permissions` me koi toggle OFF karo to `execute_tool()` us tool ko immediately block karta hai.
- **Protected root guard + Auto-backup Undo:** Delete popup OFF hone par bhi `C:\`, `C:\Windows`, `Home`, `OneDrive`, `Desktop`/`Documents`/`Downloads`/`Pictures` root delete blocked hain, aur har delete/overwrite ka backup `data/backups/` me save hota hai.
- **Draft-only email & form previews:** Emails/cover letters bina approval kabhi send nahi hote.
- **Instant kill switch:** `"ruko"`, `"bas"`, `"stop"`, `"Jarvis stop"`, ya `Ctrl+Shift+X`.

---

## 6. Automated Testing (`32/32 PASS`)
Run anytime:
```powershell
.\.venv\Scripts\python.exe -m unittest tests\test_jarvis_suite.py tests\test_master_v2_suite.py tests\test_ai_lab.py tests\test_universal_scanner.py tests\test_qa_devops.py tests\test_nextgen_15.py -v
```
- `test_jarvis_suite.py` — Hardware profile, voice stop, timer, permission block, Undo backup, reminders, FTS5 RAG secret skip, Java explainer, email draft, routines.
- `test_master_v2_suite.py` — Full Menu A/B/C workflow, concurrent edit guard, selective undo, bookmarks, decision notes, expiring watcher, Java loop trace, cost calculator, read-only Guide Me.
- `test_ai_lab.py` — Java/Python bug auto-patch + backup + resume matcher score/cover letter.
- `test_universal_scanner.py` — Python AST, redacted secret detection, Java/JS/C/SQL/HTML/JSON scan, folder scan, System Doctor.
- `test_qa_devops.py` — Live mock HTTP API test, unittest runner, production audit, log analyzer, CI YAML generator.
- `test_nextgen_15.py` — 7-Agent MK Green Plus website builder + ZIP, personality/debate/client/translator, gesture math & whiteboard, Java Stack/Heap SVG, mobile PIN, demo storyboard, resource manager, knowledge graph SVG, smart home mock.

---

## 7. Honest Hardware Limitations (Is 3.8 GB RAM Core i3 Laptop Par)
- **Local LLMs (Ollama 3B–7B), `faster-whisper`, `openWakeWord`, `Silero VAD`, `sentence-transformers`:** 3.8 GB RAM par laptop freeze kar dete hain, isliye default **`Lite`** profile (Gemini Free + Fast-Path + Google STT + `edge-tts` + FTS5) best hai.
- **Optional add-ons (not auto-installed):** `opencv-python` + `mediapipe` (webcam gestures/air mouse), `ffmpeg` (demo MP4 stitching), `pypdf` (PDF parsing), `pytesseract` (Windows built-in OCR fallback active), `gcc`/`g++` (`javac` & `node --check` already installed!), aur physical Smart Home hardware (labeled mock mode active).

---

## 8. Quick Interview / Viva Q&A
- **Q: Isme real AI automation kaise hota hai, sirf hardcoded `if-else` nahi?**
  - **A:** Simple commands speed ke liye Fast-Path (`local_fallback.py`) se milliseconds me chalte hain, jabki natural/complex/multi-step orders **Gemini Tool Calling** (`brain.py` + `tools.py` ke 50+ typed JSON schemas) se real OS actions execute karke result verify karte hain.
- **Q: Agar AI galti se kuch galat delete ya overwrite kar de?**
  - **A:** Root/system paths hardcoded blocked hain, permissions toggleable hain, aur har delete/overwrite se pehle `data/backups/` me timestamped backup banta hai jise **`↶ Undo`** ya **Selective Undo** se restore kar sakte hain.
- **Q: Tumne local database SQLite hi kyu use kiya?**
  - **A:** Local desktop app ke liye zero-server setup, low RAM usage, WAL concurrency, aur built-in **FTS5** full-text document search (RAG) milta hai.
