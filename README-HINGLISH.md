# J.A.R.V.I.S. 3.0 — Complete Setup Guide (Hinglish)

Ye aapka personal **Windows 10/11 AI Desktop Assistant (JARVIS 3.0)** hai — **Green & Electric Black** HUD theme, real laptop control, voice assistant, reminders, OCR screen error explainer, permissions dashboard, aur SQLite permanent memory ke saath!

---

## 1. Quick Start (1-Click!)
1. **Pehli baar setup:** **`SETUP-JARVIS.bat`** par double-click karo.
   - Ye automatically `.venv` banayega, saari libraries install karega, aur laptop ka **hardware compatibility check** dikhayega.
2. **Roz start karne ke liye:** **`START-JARVIS.bat`** par double-click karo (ya terminal me `python main.py` chalao).
   - **Ek hi window** me Backend + Voice + Desktop UI saath chalega!

---

## 2. Project Structure (Modular Architecture)
```text
RA-ONE/
├── main.py                        # Single-command launcher (Backend + UI)
├── SETUP-JARVIS.bat               # One-click setup
├── START-JARVIS.bat               # One-click start
├── requirements.txt               # Dependencies
├── .env                           # Local API key config (NEVER share!)
├── data/
│   ├── jarvis.db                  # SQLite: chats, memories, reminders, permissions, logs
│   └── screenshots/               # Captured screenshots
└── jarvis/
    ├── config.py                  # Settings & .env loader
    ├── database.py                # SQLite persistence layer
    ├── security.py                # Emergency stop, confirmations, permissions, prompt-injection shield
    ├── hardware_check.py          # CPU/RAM/Disk checker & Ollama model advisor
    ├── ai/
    │   ├── brain.py               # LLM brain (Gemini / Groq / OpenAI / Ollama) + tool loop
    │   ├── tools.py               # Unified tool registry + permission enforcement
    │   ├── local_fallback.py      # Hinglish/English offline command parser
    │   └── no_key_brain.py        # Zero-API-key math, memory, live weather & Wikipedia Q&A
    ├── automation/
    │   ├── computer.py            # Apps (Chrome, VS Code, Eclipse, Antigravity), media, mouse/keyboard
    │   ├── files.py               # OneDrive-aware file & folder CRUD + search
    │   ├── system.py              # CPU/RAM/Disk/Battery, volume, brightness, power controls
    │   ├── browser.py             # Playwright browser automation
    │   ├── developer.py           # VS Code, project scaffolds, PowerShell, Python/JS, Git
    │   ├── vision.py              # Windows window listing, OCR (Tesseract / built-in Windows OCR), error explainer, email drafts
    │   └── reminders.py           # Hinglish/English reminders & parser
    ├── voice/
    │   ├── stt.py                 # sounddevice + Whisper (OpenAI) / Google STT (en-IN / hi-IN)
    │   ├── tts.py                 # edge-tts neural voices (EN/HI/Hinglish) + pyttsx3 offline fallback
    │   └── voice_manager.py       # Wake word "Hey Jarvis", continuous mode, "Jarvis Stop"
    ├── backend/
    │   └── server.py              # FastAPI REST + WebSocket hub + reminder scheduler
    └── ui/
        ├── theme.py               # Green & Electric Black theme
        ├── core_widget.py         # 60 FPS animated Arc Reactor core
        ├── main_window.py         # Main HUD dashboard
        ├── permissions_dialog.py  # Capability Permissions Dashboard
        ├── memory_dialog.py       # Memory, Reminders & Frequent Apps Manager
        ├── settings_dialog.py     # AI provider presets, voice & wake-word settings
        └── confirm_dialog.py      # High-risk action approval dialog
```

---

## 3. Free / Offline AI Options (No Mandatory Paid Subscription!)
1. **No-Key Smart Mode** (bina key ke):
   - Laptop control, files/folders, apps, media, reminders, notes, math, live weather, live Wikipedia/DuckDuckGo Q&A.
2. **Google Gemini (FREE Tier)** *(Low RAM laptops jaise 4 GB RAM ke liye best!)*:
   - Free key lao: https://aistudio.google.com/apikey
   - **Settings → AI Provider Preset → `Google Gemini (FREE Key)`** (`gemini-flash-lite-latest`).
3. **Groq (FREE Tier & Super Fast)**:
   - Free key lao: https://console.groq.com/keys
4. **Ollama (100% Local Offline, No API Key)**:
   - https://ollama.com se install karo.
   - `python -m jarvis.hardware_check` chala kar dekho kaunsa model fit hoga:
     - **4 GB RAM:** `tinyllama` ya `qwen2.5:0.5b` (bahut slow hoga — Gemini Free recommended!)
     - **8 GB RAM:** `ollama run llama3.2:3b`
     - **16+ GB RAM:** `ollama run qwen2.5:7b`
   - **Settings → AI Provider Preset → `Ollama (100% Local Offline)`**.

---

## 4. Example Commands (English / Hindi / Hinglish)
- `"Jarvis, Chrome kholo aur Java tutorial search karo."`
- `"Desktop par Portfolio naam ka folder banao aur usme HTML, CSS aur JavaScript ki files create karo."`
- `"VS Code kholo aur mera project open karo."` / `"Eclipse kholo"` / `"Antigravity kholo"`
- `"Meri Downloads folder ki PDF files dhundo."`
- `"Screen par jo error hai usko samjhao."`
- `"Mere laptop ki performance check karo."`
- `"Kal subah 8 baje mujhe interview ki yaad dilana."`
- `"Music pause karo"` / `"Next track"`
- `"Jarvis Stop"` (instant voice emergency stop!)

---

## 5. Security & Permissions
- **Normal Windows account** par chalta hai (Admin privileges required nahi).
- Top bar me **`🛡 Permissions`** button se har capability (Files, Delete, Vision, Mouse/Keyboard, Browser, Terminal, Power, Memory) ko ON/OFF kar sakte ho.
- Delete, shutdown, restart, aur risky terminal/git commands par hamesha **confirmation popup** aata hai.
- Emails sirf **draft** hote hain — bina approval kabhi send nahi hote.
- Webpage aur OCR text ko **`UNTRUSTED_EXTERNAL_CONTENT`** marker ke andar rakha jata hai (prompt-injection protection).
- Har tool action `data/jarvis.db` ke `action_logs` me record hota hai (API keys/passwords redacted).

---

## 6. Windows Executable (`.exe`) Build Instructions
```powershell
.\.venv\Scripts\Activate.ps1
pip install pyinstaller
pyinstaller --noconfirm --windowed --name JARVIS-3.0 --add-data "jarvis;jarvis" main.py
```
Build ke baad executable yahan milega: `dist\JARVIS-3.0\JARVIS-3.0.exe`

*(Note: `.env` file ko `.exe` ke saath hi rakhna agar API key use kar rahe ho — `.env` ko kabhi ZIP ya Git me share mat karo!)*

---

## 7. Troubleshooting
- **Mic sunta nahi / jaldi band hota hai:** **`⚙ Settings` → `Mic Sensitivity`** ko `0.020` se `0.012` karo; seedha bolne ke liye **`🎤 Speak Now`** (`Ctrl+M`) use karo.
- **Playwright browser error:** `.venv` me chalao: `playwright install chromium`
- **Desktop par folder nahi dikhta:** Ye OneDrive-aware hai (`C:\Users\<user>\OneDrive\Desktop` automatically use karta hai).
- **Port 8765 busy:** Purani JARVIS window band karo ya Task Manager me purana `python.exe` end karo.
