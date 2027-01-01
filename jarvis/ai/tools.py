"""OpenAI tool/function schemas and unified dispatcher for JARVIS 3.0."""

from __future__ import annotations

import json
from typing import Any, Callable

from jarvis.automation import browser as browser_mod
from jarvis.automation import (
    bug_patcher,
    computer,
    developer,
    docs_rag,
    files,
    interactive_tools,
    preview_lab,
    project_memory,
    qa_devops,
    reminders,
    resume_matcher,
    routines,
    system,
    undo,
    universal_scanner,
    vision,
    workflows,
)
from jarvis.database import db
from jarvis.nextgen import multi_agent, personality_debate, studio_extras, vision_gestures
from jarvis.security import EmergencyStopError, emergency_stop, wrap_untrusted

# High-risk tools recorded explicitly in audit log
HIGH_RISK_TOOLS = {"delete_path", "restart_computer", "shutdown_computer", "run_terminal_command", "git_command"}

# Map every tool to its toggleable permission capability in the Permissions Dashboard
TOOL_PERMISSIONS: dict[str, str] = {
    "open_app": "apps_control", "close_app": "apps_control", "list_running_apps": "apps_control",
    "media_control": "apps_control", "get_frequent_apps": "apps_control",
    "get_mouse_position": "mouse_keyboard", "move_mouse": "mouse_keyboard", "click_mouse": "mouse_keyboard",
    "type_text": "mouse_keyboard", "press_key": "mouse_keyboard", "press_hotkey": "mouse_keyboard",
    "scroll_screen": "mouse_keyboard",
    "take_screenshot": "screen_vision", "get_active_window": "screen_vision", "list_open_windows": "screen_vision",
    "read_screen_text": "screen_vision", "analyze_screen_error": "screen_vision",
    "list_directory": "files_read", "read_file": "files_read", "search_files": "files_read",
    "create_folder": "files_write", "create_file": "files_write", "rename_path": "files_write",
    "copy_path": "files_write", "move_path": "files_write",
    "delete_path": "files_delete",
    "get_system_stats": "system_controls", "get_top_processes": "system_controls",
    "get_volume": "system_controls", "set_volume": "system_controls", "adjust_volume": "system_controls",
    "mute_volume": "system_controls", "get_brightness": "system_controls", "set_brightness": "system_controls",
    "lock_computer": "power_controls", "restart_computer": "power_controls",
    "shutdown_computer": "power_controls", "cancel_shutdown": "power_controls",
    "browser_navigate": "browser_automation", "browser_new_tab": "browser_automation",
    "browser_close_tab": "browser_automation", "browser_list_tabs": "browser_automation",
    "browser_switch_tab": "browser_automation", "browser_google_search": "browser_automation",
    "browser_youtube_search": "browser_automation", "browser_read_page": "browser_automation",
    "browser_click": "browser_automation", "browser_fill_form": "browser_automation",
    "browser_scroll": "browser_automation", "browser_go_back": "browser_automation",
    "browser_go_forward": "browser_automation", "browser_reload": "browser_automation",
    "browser_download_file": "browser_automation", "browser_close": "browser_automation",
    "draft_email": "browser_automation",
    "open_in_vscode": "apps_control", "create_project": "files_write",
    "run_terminal_command": "terminal_commands", "execute_code": "terminal_commands", "git_command": "terminal_commands",
    "remember_fact": "memory_reminders", "recall_facts": "memory_reminders",
    "add_reminder": "memory_reminders", "list_reminders": "memory_reminders",
    "complete_reminder": "memory_reminders", "delete_reminder": "memory_reminders",
    "index_docs_folder": "files_read", "search_docs": "files_read", "revoke_docs_folder": "files_read",
    "undo_last_file_action": "files_write", "list_undo_actions": "files_read",
    "start_timer": "memory_reminders", "list_timers": "memory_reminders", "cancel_timer": "memory_reminders",
    "explain_java_error": "files_read", "study_topic_from_docs": "files_read",
    "check_web_responsive": "browser_automation",
    "list_routines": "apps_control", "run_routine": "apps_control",
    "selective_undo_patch": "files_write",
    "trace_java_for_loop": "files_read", "calculate_website_cost": "memory_reminders",
    "get_guide_steps": "screen_vision",
    "save_bookmark": "memory_reminders", "resume_bookmark": "memory_reminders",
    "save_decision": "memory_reminders", "explain_decision": "memory_reminders",
    "explain_and_patch_code": "files_read", "match_resume_to_job": "browser_automation",
    "scan_code": "files_read", "scan_project_folder": "files_read", "scan_system_health": "system_controls",
    "test_api_endpoint": "browser_automation", "run_project_tests": "terminal_commands",
    "audit_production_readiness": "files_read", "analyze_log_text": "files_read",
    "generate_ci_workflow": "files_write",
    "build_website_multi_agent": "files_write", "set_personality_mode": "memory_reminders",
    "run_ai_debate": "files_read", "visualize_java_memory": "files_read",
    "wireframe_to_code": "files_write", "build_knowledge_graph": "memory_reminders",
    "control_smart_home": "system_controls",
}


def _fn(name: str, description: str, properties: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            },
        },
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    # --- Computer & App Control ---
    _fn("open_app", "Open a Windows application (Chrome, VS Code, Notepad, Calculator, Explorer, Paint, Terminal, etc.).", {
        "app_name": {"type": "string", "description": "Application name or executable path."},
        "argument": {"type": "string", "description": "Optional file/URL argument to pass to the app."},
    }, ["app_name"]),
    _fn("close_app", "Close a running Windows application by name.", {
        "app_name": {"type": "string", "description": "Application name to close."},
    }, ["app_name"]),
    _fn("list_running_apps", "List currently running applications/processes.", {
        "limit": {"type": "integer", "description": "Maximum number of apps to return."},
    }),
    _fn("get_mouse_position", "Get current mouse cursor position and screen dimensions.", {}),
    _fn("move_mouse", "Move mouse cursor to screen coordinates (x, y).", {
        "x": {"type": "integer"},
        "y": {"type": "integer"},
        "duration": {"type": "number"},
    }, ["x", "y"]),
    _fn("click_mouse", "Click mouse button at optional (x, y) coordinates.", {
        "x": {"type": "integer"},
        "y": {"type": "integer"},
        "button": {"type": "string", "enum": ["left", "right", "middle"]},
        "clicks": {"type": "integer"},
    }),
    _fn("type_text", "Type text using keyboard simulation (supports Unicode/Hindi via clipboard).", {
        "text": {"type": "string"},
        "press_enter": {"type": "boolean"},
    }, ["text"]),
    _fn("press_key", "Press a single keyboard key (enter, tab, esc, space, backspace, etc.).", {
        "key": {"type": "string"},
    }, ["key"]),
    _fn("press_hotkey", "Press a keyboard shortcut combination like ['ctrl', 'c'] or ['alt', 'tab'].", {
        "keys": {"type": "array", "items": {"type": "string"}},
    }, ["keys"]),
    _fn("scroll_screen", "Scroll the screen vertically. Positive = up, negative = down.", {
        "amount": {"type": "integer", "description": "e.g. -500 to scroll down, 500 to scroll up."},
    }),
    _fn("take_screenshot", "Capture a screenshot of the desktop and save it.", {
        "filename": {"type": "string"},
        "open_after": {"type": "boolean"},
    }),

    # --- File & Folder Management ---
    _fn("list_directory", "List files and folders inside a directory (supports 'desktop', 'documents', 'downloads').", {
        "path": {"type": "string"},
    }),
    _fn("create_folder", "Create a new folder.", {"path": {"type": "string"}}, ["path"]),
    _fn("create_file", "Create or write a text/code file.", {
        "path": {"type": "string"},
        "content": {"type": "string"},
        "overwrite": {"type": "boolean"},
    }, ["path", "content"]),
    _fn("read_file", "Read contents of a local text/code file.", {"path": {"type": "string"}}, ["path"]),
    _fn("rename_path", "Rename a file or folder.", {
        "src_path": {"type": "string"},
        "new_name": {"type": "string"},
    }, ["src_path", "new_name"]),
    _fn("copy_path", "Copy a file or folder.", {
        "src_path": {"type": "string"},
        "dst_path": {"type": "string"},
    }, ["src_path", "dst_path"]),
    _fn("move_path", "Move a file or folder.", {
        "src_path": {"type": "string"},
        "dst_path": {"type": "string"},
    }, ["src_path", "dst_path"]),
    _fn("delete_path", "Delete a file or folder. Always asks user confirmation automatically.", {
        "path": {"type": "string"},
    }, ["path"]),
    _fn("search_files", "Search files and folders on the computer by name.", {
        "query": {"type": "string"},
        "root_dir": {"type": "string"},
    }, ["query"]),

    # --- System Monitoring & Controls ---
    _fn("get_system_stats", "Get live CPU, RAM, disk, battery, network speed, and uptime stats.", {}),
    _fn("get_top_processes", "List top CPU or RAM consuming processes.", {
        "limit": {"type": "integer"},
        "sort_by": {"type": "string", "enum": ["memory", "cpu"]},
    }),
    _fn("get_volume", "Get current system speaker volume and mute status.", {}),
    _fn("set_volume", "Set system speaker volume (0-100).", {"level": {"type": "integer"}}, ["level"]),
    _fn("adjust_volume", "Increase or decrease system volume by delta (e.g. +10 or -15).", {"delta": {"type": "integer"}}, ["delta"]),
    _fn("mute_volume", "Mute or unmute system audio.", {"mute": {"type": "boolean"}}, ["mute"]),
    _fn("get_brightness", "Get current display brightness.", {}),
    _fn("set_brightness", "Set display brightness (0-100).", {"level": {"type": "integer"}}, ["level"]),
    _fn("lock_computer", "Lock the Windows workstation.", {}),
    _fn("restart_computer", "Restart the computer (always asks user confirmation first).", {}),
    _fn("shutdown_computer", "Shut down the computer (always asks user confirmation first).", {}),
    _fn("cancel_shutdown", "Abort a scheduled shutdown or restart.", {}),

    # --- Browser Automation (Playwright) ---
    _fn("browser_navigate", "Open a website URL in the controlled browser.", {"url": {"type": "string"}}, ["url"]),
    _fn("browser_new_tab", "Open a new browser tab, optionally navigating to a URL.", {"url": {"type": "string"}}),
    _fn("browser_close_tab", "Close the active or indexed browser tab.", {"tab_index": {"type": "integer"}}),
    _fn("browser_list_tabs", "List all open browser tabs with index, title, and URL.", {}),
    _fn("browser_switch_tab", "Switch focus to a browser tab by index.", {"tab_index": {"type": "integer"}}, ["tab_index"]),
    _fn("browser_google_search", "Search Google and return top results.", {"query": {"type": "string"}}, ["query"]),
    _fn("browser_youtube_search", "Search YouTube for videos and optionally play the first video immediately.", {
        "query": {"type": "string"},
        "play_first": {"type": "boolean"},
    }, ["query"]),
    _fn("browser_read_page", "Read the visible text content and links from the current browser page (or given URL).", {
        "url": {"type": "string"},
    }),
    _fn("browser_click", "Click a button or link on the current webpage by CSS selector or visible text.", {
        "selector_or_text": {"type": "string"},
    }, ["selector_or_text"]),
    _fn("browser_fill_form", "Fill form input fields on the current webpage.", {
        "fields": {"type": "object", "description": "Mapping of CSS selector/label/placeholder to text value."},
        "submit_selector": {"type": "string"},
    }, ["fields"]),
    _fn("browser_scroll", "Scroll the current browser webpage up or down.", {
        "direction": {"type": "string", "enum": ["up", "down"]},
        "amount": {"type": "integer"},
    }),
    _fn("browser_go_back", "Navigate back in the active browser tab.", {}),
    _fn("browser_go_forward", "Navigate forward in the active browser tab.", {}),
    _fn("browser_reload", "Reload the active browser tab.", {}),
    _fn("browser_download_file", "Download a file from a direct URL into JARVIS downloads folder.", {
        "url": {"type": "string"},
        "filename": {"type": "string"},
    }, ["url"]),
    _fn("browser_close", "Close the automated browser instance.", {}),

    # --- Developer Assistant ---
    _fn("open_in_vscode", "Open a folder or file in Visual Studio Code.", {"path": {"type": "string"}}),
    _fn("create_project", "Create a new starter project folder (python, fastapi, web, node).", {
        "name": {"type": "string"},
        "template": {"type": "string", "enum": ["python", "fastapi", "web", "node"]},
        "parent_dir": {"type": "string"},
        "open_vscode": {"type": "boolean"},
    }, ["name"]),
    _fn("run_terminal_command", "Run a PowerShell terminal command. Dangerous commands automatically ask user confirmation.", {
        "command": {"type": "string"},
        "cwd": {"type": "string"},
    }, ["command"]),
    _fn("execute_code", "Execute Python or JavaScript code snippet and return output.", {
        "language": {"type": "string", "enum": ["python", "javascript"]},
        "code": {"type": "string"},
    }, ["language", "code"]),
    _fn("git_command", "Run a Git command in a repository. Destructive commands ask confirmation.", {
        "args": {"type": "string", "description": "Arguments after 'git', e.g. 'status', 'log -n 5', 'add .', 'commit -m \"msg\"'."},
        "repo_path": {"type": "string"},
    }, ["args"]),

    # --- Long-term Memory, Reminders, Media, Vision & Email Draft ---
    _fn("media_control", "Control media playback (play_pause, next, prev, stop).", {
        "action": {"type": "string", "enum": ["play_pause", "next", "prev", "stop"]},
    }, ["action"]),
    _fn("get_frequent_apps", "Get the user's most frequently launched applications.", {}),
    _fn("get_active_window", "Get the title of the currently active application window.", {}),
    _fn("list_open_windows", "List visible top-level application windows.", {}),
    _fn("read_screen_text", "Capture screen and extract visible text via OCR (Tesseract or built-in Windows OCR).", {
        "ask_permission": {"type": "boolean"},
    }),
    _fn("analyze_screen_error", "Capture screen, read OCR text, detect errors, and suggest solutions.", {}),
    _fn("draft_email", "Prepare an email draft safely (NEVER sends automatically).", {
        "to": {"type": "string"},
        "subject": {"type": "string"},
        "body": {"type": "string"},
        "open_mail_app": {"type": "boolean"},
    }, ["to", "subject", "body"]),
    _fn("add_reminder", "Set a persistent SQLite reminder (supports Hinglish time like 'kal subah 8 baje', 'in 10 minutes').", {
        "text": {"type": "string"},
        "when": {"type": "string", "description": "Optional time string or ISO datetime."},
    }, ["text"]),
    _fn("list_reminders", "List saved reminders.", {
        "include_done": {"type": "boolean"},
    }),
    _fn("complete_reminder", "Mark a reminder as done.", {"reminder_id": {"type": "integer"}}, ["reminder_id"]),
    _fn("delete_reminder", "Delete a reminder by ID.", {"reminder_id": {"type": "integer"}}, ["reminder_id"]),
    _fn("remember_fact", "Store a persistent user preference or fact in JARVIS SQLite memory.", {
        "key": {"type": "string"},
        "value": {"type": "string"},
        "category": {"type": "string"},
    }, ["key", "value"]),
    _fn("recall_facts", "Retrieve all saved memories and preferences.", {}),
    # --- Local Docs RAG, Undo, Timers, Coding, Study, Web Check & Routines ---
    _fn("index_docs_folder", "Index selected folder (PDF/DOCX/TXT/MD/Java/HTML/CSS/JS) into SQLite FTS5.", {
        "folder": {"type": "string"},
    }, ["folder"]),
    _fn("search_docs", "Search indexed local documents using SQLite FTS5 with exact citations.", {
        "query": {"type": "string"},
        "limit": {"type": "integer"},
    }, ["query"]),
    _fn("revoke_docs_folder", "Remove a folder from the local document index.", {"folder": {"type": "string"}}, ["folder"]),
    _fn("undo_last_file_action", "Restore the most recently overwritten/deleted file from backup.", {}),
    _fn("list_undo_actions", "List available file Undo backups.", {}),
    _fn("start_timer", "Start a real countdown timer (e.g. 1500 sec = 25 min).", {
        "duration_sec": {"type": "integer"},
        "label": {"type": "string"},
    }, ["duration_sec"]),
    _fn("list_timers", "List active countdown timers.", {}),
    _fn("cancel_timer", "Cancel a running timer by ID.", {"timer_id": {"type": "integer"}}, ["timer_id"]),
    _fn("explain_java_error", "Explain a Java compiler/runtime error in Hinglish with line & minimal fix.", {
        "error_text": {"type": "string"},
    }, ["error_text"]),
    _fn("study_topic_from_docs", "Search indexed PDFs/notes for a study topic and generate an interview question.", {
        "topic": {"type": "string"},
    }, ["topic"]),
    _fn("check_web_responsive", "Audit an HTML file or URL at desktop (1280px) & mobile (390px) for overflow/errors.", {
        "url_or_path": {"type": "string"},
    }, ["url_or_path"]),
    _fn("list_routines", "List saved user routines (Coding Mode, Study Mode, custom).", {}),
    _fn("run_routine", "Execute a saved routine by name or trigger phrase.", {
        "name_or_trigger": {"type": "string"},
    }, ["name_or_trigger"]),
    _fn("selective_undo_patch", "Undo ONLY one named CSS patch (e.g. 'animation') while keeping layout, font_size, and newer edits.", {
        "project_dir": {"type": "string"},
        "patch_name": {"type": "string"},
    }, ["project_dir", "patch_name"]),
    _fn("trace_java_for_loop", "Generate a verified step-by-step trace for a simple Java for-loop.", {
        "start": {"type": "integer"}, "limit": {"type": "integer"}, "step": {"type": "integer"},
        "op": {"type": "string", "enum": ["print", "sum"]},
    }),
    _fn("calculate_website_cost", "Calculate an itemized website estimate in INR (never sends anything).", {
        "features": {"type": "array", "items": {"type": "object"}},
        "hourly_rate_inr": {"type": "number"},
        "discount_percent": {"type": "number"},
    }, ["features"]),
    _fn("get_guide_steps", "Return read-only Guide Me steps (NEVER clicks or types on user's behalf).", {
        "topic": {"type": "string"},
    }, ["topic"]),
    _fn("save_bookmark", "Save a project bookmark with file hashes, open tasks, decisions, and next action.", {
        "project_name": {"type": "string"}, "project_dir": {"type": "string"},
        "next_action": {"type": "string"},
    }, ["project_name", "project_dir"]),
    _fn("resume_bookmark", "Resume a saved project bookmark and report files changed since last time.", {
        "project_name": {"type": "string"},
    }, ["project_name"]),
    _fn("save_decision", "Save an approved design/code decision note with reason and evidence.", {
        "project_name": {"type": "string"}, "topic": {"type": "string"}, "reason": {"type": "string"},
    }, ["project_name", "topic", "reason"]),
    _fn("explain_decision", "Look up remembered reasons for a decision (clearly says if no record exists).", {
        "topic_query": {"type": "string"},
    }, ["topic_query"]),
    _fn("explain_and_patch_code", "Explain a Java or Python bug in Hinglish and generate a minimal patch + diff.", {
        "code": {"type": "string"},
        "error_log": {"type": "string"},
        "language": {"type": "string", "enum": ["auto", "java", "python"]},
    }, ["code"]),
    _fn("match_resume_to_job", "Compare a resume against a job description (or public URL), score match %, list missing skills, and draft cover letter.", {
        "resume_text": {"type": "string"},
        "job_description": {"type": "string"},
        "job_url": {"type": "string"},
        "company_name": {"type": "string"},
        "role_title": {"type": "string"},
    }, ["resume_text"]),
    _fn("scan_code", "Scan ANY code (Python, Java, JS, TS, C, C++, HTML, CSS, SQL, JSON, PowerShell, Bash) for syntax, bugs, and secret leaks.", {
        "code": {"type": "string"},
        "filename": {"type": "string"},
        "language": {"type": "string"},
    }, ["code"]),
    _fn("scan_project_folder", "Scan every source file in a project folder and report languages, top buggy files, and security/bug findings.", {
        "folder": {"type": "string"},
    }, ["folder"]),
    _fn("scan_system_health", "Run a full system health diagnostic scan (RAM hogs, CPU, disk, battery, network, DB integrity, dev compilers) with score /100.", {}),
    _fn("test_api_endpoint", "Test an HTTP/REST API endpoint, measure latency ms, and assert status/body.", {
        "url": {"type": "string"}, "method": {"type": "string"},
        "expected_status": {"type": "integer"}, "expected_contains": {"type": "string"},
    }, ["url"]),
    _fn("run_project_tests", "Auto-detect and run Python (pytest/unittest), Node (npm test), or Java (Maven/Gradle) tests.", {
        "folder": {"type": "string"},
    }, ["folder"]),
    _fn("audit_production_readiness", "Audit a project folder for production blockers (.gitignore, secrets, tests, manifests, DEBUG flags, large files).", {
        "folder": {"type": "string"},
    }, ["folder"]),
    _fn("analyze_log_text", "Analyze a log file path or log text for CRITICAL/ERROR counts and top repeated error signatures.", {
        "log_text_or_path": {"type": "string"},
    }, ["log_text_or_path"]),
    _fn("generate_ci_workflow", "Generate a GitHub Actions CI YAML workflow for python, node, or java.", {
        "stack": {"type": "string", "enum": ["python", "node", "java"]},
        "save_to_project": {"type": "string"},
    }, ["stack"]),
    _fn("build_website_multi_agent", "Run the 7-Agent Studio (PM, Research, Design, Dev, Test, Review, Teach) to build a complete responsive website + ZIP.", {
        "brand_or_request": {"type": "string"},
    }, ["brand_or_request"]),
    _fn("set_personality_mode", "Switch JARVIS AI personality: professional, funny, teacher, or coding_partner.", {
        "mode": {"type": "string", "enum": ["professional", "funny", "teacher", "coding_partner"]},
    }, ["mode"]),
    _fn("run_ai_debate", "Compare multiple engineering approaches with pros, cons & Hinglish verdict.", {
        "topic": {"type": "string"},
    }, ["topic"]),
    _fn("visualize_java_memory", "Generate Java Stack/Heap memory diagram + SVG.", {
        "java_code": {"type": "string"},
    }, ["java_code"]),
    _fn("wireframe_to_code", "Convert digital whiteboard wireframe sketch text into responsive HTML & CSS.", {
        "sketch_text": {"type": "string"},
    }, ["sketch_text"]),
    _fn("build_knowledge_graph", "Build an interconnected personal knowledge graph SVG from memories, apps & reminders.", {}),
    _fn("control_smart_home", "Control a compatible smart home device (webhook) or safe mock simulation.", {
        "device": {"type": "string"}, "action": {"type": "string", "enum": ["on", "off", "toggle"]},
    }, ["device", "action"]),
]


DISPATCH_TABLE: dict[str, Callable[..., dict[str, Any]]] = {
    # Computer
    "open_app": lambda a: computer.open_app(a["app_name"], a.get("argument")),
    "close_app": lambda a: computer.close_app(a["app_name"]),
    "list_running_apps": lambda a: computer.list_running_apps(a.get("limit", 30)),
    "get_mouse_position": lambda a: computer.get_mouse_position(),
    "move_mouse": lambda a: computer.move_mouse(a["x"], a["y"], a.get("duration", 0.25)),
    "click_mouse": lambda a: computer.click_mouse(a.get("x"), a.get("y"), a.get("button", "left"), a.get("clicks", 1)),
    "type_text": lambda a: computer.type_text(a["text"], press_enter=a.get("press_enter", False)),
    "press_key": lambda a: computer.press_key(a["key"]),
    "press_hotkey": lambda a: computer.press_hotkey(a["keys"]),
    "scroll_screen": lambda a: computer.scroll_screen(a.get("amount", -500)),
    "take_screenshot": lambda a: computer.take_screenshot(a.get("filename"), a.get("open_after", False)),
    # Files
    "list_directory": lambda a: files.list_directory(a.get("path", "desktop")),
    "create_folder": lambda a: files.create_folder(a["path"]),
    "create_file": lambda a: files.create_file(a["path"], a.get("content", ""), a.get("overwrite", False)),
    "read_file": lambda a: files.read_file(a["path"]),
    "rename_path": lambda a: files.rename_path(a["src_path"], a["new_name"]),
    "copy_path": lambda a: files.copy_path(a["src_path"], a["dst_path"]),
    "move_path": lambda a: files.move_path(a["src_path"], a["dst_path"]),
    "delete_path": lambda a: files.delete_path(a["path"]),
    "search_files": lambda a: files.search_files(a["query"], a.get("root_dir")),
    # System
    "get_system_stats": lambda a: system.get_system_stats(),
    "get_top_processes": lambda a: system.get_top_processes(a.get("limit", 8), a.get("sort_by", "memory")),
    "get_volume": lambda a: system.get_volume(),
    "set_volume": lambda a: system.set_volume(a["level"]),
    "adjust_volume": lambda a: system.adjust_volume(a["delta"]),
    "mute_volume": lambda a: system.mute_volume(a["mute"]),
    "get_brightness": lambda a: system.get_brightness(),
    "set_brightness": lambda a: system.set_brightness(a["level"]),
    "lock_computer": lambda a: system.lock_computer(),
    "restart_computer": lambda a: system.restart_computer(),
    "shutdown_computer": lambda a: system.shutdown_computer(),
    "cancel_shutdown": lambda a: system.cancel_shutdown(),
    # Browser
    "browser_navigate": lambda a: browser_mod.browser.navigate(a["url"]),
    "browser_new_tab": lambda a: browser_mod.browser.new_tab(a.get("url")),
    "browser_close_tab": lambda a: browser_mod.browser.close_tab(a.get("tab_index")),
    "browser_list_tabs": lambda a: browser_mod.browser.list_tabs(),
    "browser_switch_tab": lambda a: browser_mod.browser.switch_tab(a["tab_index"]),
    "browser_google_search": lambda a: browser_mod.browser.google_search(a["query"]),
    "browser_youtube_search": lambda a: browser_mod.browser.youtube_search(a["query"], a.get("play_first", False)),
    "browser_read_page": lambda a: browser_mod.browser.read_page(a.get("url")),
    "browser_click": lambda a: browser_mod.browser.click(a["selector_or_text"]),
    "browser_fill_form": lambda a: browser_mod.browser.fill_form(a["fields"], a.get("submit_selector")),
    "browser_scroll": lambda a: browser_mod.browser.scroll(a.get("direction", "down"), a.get("amount", 700)),
    "browser_go_back": lambda a: browser_mod.browser.go_back(),
    "browser_go_forward": lambda a: browser_mod.browser.go_forward(),
    "browser_reload": lambda a: browser_mod.browser.reload(),
    "browser_download_file": lambda a: browser_mod.browser.download_file(a["url"], a.get("filename")),
    "browser_close": lambda a: browser_mod.browser.close(),
    # Developer
    "open_in_vscode": lambda a: developer.open_in_vscode(a.get("path")),
    "create_project": lambda a: developer.create_project(a["name"], a.get("template", "python"), a.get("parent_dir"), a.get("open_vscode", False)),
    "run_terminal_command": lambda a: developer.run_terminal_command(a["command"], a.get("cwd")),
    "execute_code": lambda a: developer.execute_code(a["language"], a["code"]),
    "git_command": lambda a: developer.git_command(a["args"], a.get("repo_path")),
    # Media / Vision / Reminders / Draft Email
    "media_control": lambda a: computer.media_control(a["action"]),
    "get_frequent_apps": lambda a: {"success": True, "apps": db.get_frequent_apps(10)},
    "get_active_window": lambda a: vision.get_active_window(),
    "list_open_windows": lambda a: vision.list_open_windows(a.get("limit", 30)),
    "read_screen_text": lambda a: vision.read_screen_text(bool(a.get("ask_permission", False))),
    "analyze_screen_error": lambda a: vision.analyze_screen_error(),
    "draft_email": lambda a: vision.draft_email(a["to"], a["subject"], a["body"], bool(a.get("open_mail_app", False))),
    "add_reminder": lambda a: reminders.add_reminder(a["text"], a.get("when", "")),
    "list_reminders": lambda a: reminders.list_reminders(bool(a.get("include_done", False))),
    "complete_reminder": lambda a: reminders.complete_reminder(int(a["reminder_id"])),
    "delete_reminder": lambda a: reminders.delete_reminder(int(a["reminder_id"])),
    # Memory
    "remember_fact": lambda a: (db.set_memory(a["key"], a["value"], a.get("category", "general")) or {"success": True, "message": f"Remembered {a['key']}."}),
    "recall_facts": lambda a: {"success": True, "memories": db.get_memories()},
    # Docs RAG, Undo, Timers, Coding, Study, Web Check & Routines
    "index_docs_folder": lambda a: docs_rag.docs_index.index_folder(a["folder"]),
    "search_docs": lambda a: docs_rag.docs_index.search(a["query"], int(a.get("limit", 5))),
    "revoke_docs_folder": lambda a: docs_rag.docs_index.revoke_folder(a["folder"]),
    "undo_last_file_action": lambda a: undo.undo_last_action(),
    "list_undo_actions": lambda a: {"success": True, "items": undo.list_undo_actions()},
    "start_timer": lambda a: workflows.start_timer(int(a["duration_sec"]), str(a.get("label", "Timer"))),
    "list_timers": lambda a: workflows.list_timers(),
    "cancel_timer": lambda a: workflows.cancel_timer(int(a["timer_id"])),
    "explain_java_error": lambda a: workflows.explain_java_error(a["error_text"]),
    "study_topic_from_docs": lambda a: workflows.study_topic_from_docs(a["topic"]),
    "check_web_responsive": lambda a: workflows.check_web_responsive(a["url_or_path"]),
    "list_routines": lambda a: {"success": True, "routines": routines.routines_store.list_routines()},
    "run_routine": lambda a: _run_routine_tool(a["name_or_trigger"]),
    "selective_undo_patch": lambda a: preview_lab.selective_undo_patch(a["project_dir"], a["patch_name"]),
    "trace_java_for_loop": lambda a: interactive_tools.trace_java_for_loop(
        int(a.get("start", 0)), int(a.get("limit", 5)), int(a.get("step", 1)), str(a.get("op", "print"))
    ),
    "calculate_website_cost": lambda a: interactive_tools.calculate_website_cost(
        list(a.get("features", [])), float(a.get("hourly_rate_inr", 500)), float(a.get("discount_percent", 0))
    ),
    "get_guide_steps": lambda a: interactive_tools.get_guide_steps(a["topic"]),
    "save_bookmark": lambda a: project_memory.project_memory.save_bookmark(
        a["project_name"], a["project_dir"], next_action=str(a.get("next_action", ""))
    ),
    "resume_bookmark": lambda a: project_memory.project_memory.resume_bookmark(a["project_name"]),
    "save_decision": lambda a: project_memory.project_memory.save_decision(
        a["project_name"], a["topic"], a["reason"], str(a.get("evidence", ""))
    ),
    "explain_decision": lambda a: project_memory.project_memory.explain_decision(a["topic_query"]),
    "explain_and_patch_code": lambda a: bug_patcher.analyze_and_patch(a["code"], a.get("error_log", ""), a.get("language", "auto")),
    "match_resume_to_job": lambda a: resume_matcher.match_resume_to_job(
        a["resume_text"], a.get("job_description", ""), company_name=a.get("company_name", "Hiring Team"),
        role_title=a.get("role_title", "Software Developer"), job_url=a.get("job_url"),
    ),
    "scan_code": lambda a: universal_scanner.scan_code(a["code"], a.get("filename", ""), a.get("language", "auto")),
    "scan_project_folder": lambda a: universal_scanner.scan_project_folder(a["folder"]),
    "scan_system_health": lambda a: universal_scanner.scan_system_health(),
    "test_api_endpoint": lambda a: qa_devops.test_api_endpoint(
        a["url"], a.get("method", "GET"), int(a.get("expected_status", 200)), a.get("expected_contains", "")
    ),
    "run_project_tests": lambda a: qa_devops.run_project_tests(a["folder"]),
    "audit_production_readiness": lambda a: qa_devops.audit_production_readiness(a["folder"]),
    "analyze_log_text": lambda a: qa_devops.analyze_log_text(a["log_text_or_path"]),
    "generate_ci_workflow": lambda a: qa_devops.generate_ci_workflow(a.get("stack", "python"), a.get("save_to_project")),
    "build_website_multi_agent": lambda a: multi_agent.run_multi_agent_website_builder(a["brand_or_request"]),
    "set_personality_mode": lambda a: personality_debate.set_personality(a["mode"]),
    "run_ai_debate": lambda a: personality_debate.run_debate(a["topic"]),
    "visualize_java_memory": lambda a: studio_extras.visualize_java_memory(a["java_code"]),
    "wireframe_to_code": lambda a: vision_gestures.wireframe_to_code(a["sketch_text"]),
    "build_knowledge_graph": lambda a: studio_extras.build_knowledge_graph(),
    "control_smart_home": lambda a: studio_extras.control_smart_home(a["device"], a["action"]),
}


def _run_routine_tool(name_or_trigger: str) -> dict[str, Any]:
    target = name_or_trigger.strip().lower()
    for r in routines.routines_store.list_routines():
        if not r["enabled"]:
            continue
        if target in (r["name"].lower(), r["trigger_phrase"].lower()) or r["trigger_phrase"].lower() in target:
            results = []
            for step in r["steps"]:
                res = execute_tool(step["tool"], step.get("arguments", {}))
                results.append({"tool": step["tool"], "success": bool(res.get("success", False)), "result": res})
            routines.routines_store.mark_run(r["id"])
            return {"success": True, "routine": r["name"], "steps": results}
    return {"success": False, "error": f"No enabled routine matched '{name_or_trigger}'."}


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute a registered tool with permission checking, emergency-stop checking, and SQLite audit logging."""
    emergency_stop.check_or_raise()
    handler = DISPATCH_TABLE.get(name)
    if not handler:
        return {"success": False, "error": f"Unknown tool: {name}"}

    risk = "high" if name in HIGH_RISK_TOOLS else "low"

    # Enforce user's Permissions Dashboard toggles!
    cap = TOOL_PERMISSIONS.get(name)
    if cap:
        perms = db.get_permissions()
        if not perms.get(cap, True):
            msg = f"Permission '{cap}' is turned OFF in Permissions Dashboard. Please enable it to run '{name}'."
            db.log_action(name, arguments, risk_level=risk, approved=False, success=False, result_preview=msg)
            return {"success": False, "permission_denied": True, "capability": cap, "error": msg}

    try:
        result = handler(arguments)
        # Track frequently used applications
        if name == "open_app" and result.get("success") and arguments.get("app_name"):
            db.record_app_usage(str(arguments["app_name"]))
        # Treat fetched webpage content strictly as untrusted data (prompt-injection defense)
        if name == "browser_read_page" and isinstance(result, dict) and result.get("text"):
            result["text"] = wrap_untrusted(str(result["text"]))
        success = bool(result.get("success", True))
        cancelled = bool(result.get("cancelled", False))
        db.log_action(
            action_name=name,
            arguments=arguments,
            risk_level=risk,
            approved=not cancelled,
            success=success,
            result_preview=json.dumps(result, default=str)[:400],
        )
        return result
    except EmergencyStopError:
        db.log_action(name, arguments, risk_level=risk, approved=False, success=False, result_preview="Emergency stop")
        raise
    except Exception as exc:
        err = {"success": False, "error": f"{type(exc).__name__}: {exc}"}
        db.log_action(name, arguments, risk_level=risk, approved=True, success=False, result_preview=str(exc))
        return err
