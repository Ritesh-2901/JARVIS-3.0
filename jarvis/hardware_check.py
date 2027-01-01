"""Automatic Hardware Compatibility Checker, Audio Probe & Profile Advisor (Lite / Balanced / Advanced)."""

from __future__ import annotations

import platform
import shutil
import sys
import time
from typing import Any

import psutil


def _list_audio_devices() -> dict[str, list[str]]:
    """List human-readable audio device names (NO hardware/device IDs collected)."""
    inputs: list[str] = []
    outputs: list[str] = []
    try:
        import sounddevice as sd

        for dev in sd.query_devices():
            name = str(dev.get("name", "")).strip()
            if not name:
                continue
            if dev.get("max_input_channels", 0) > 0 and name not in inputs:
                inputs.append(name)
            if dev.get("max_output_channels", 0) > 0 and name not in outputs:
                outputs.append(name)
    except Exception:
        pass
    return {"inputs": inputs[:6], "outputs": outputs[:6]}


def _micro_benchmark_ms() -> float:
    t0 = time.perf_counter()
    _ = sum(i * i for i in range(15000))
    return round((time.perf_counter() - t0) * 1000.0, 2)


def check_hardware() -> dict[str, Any]:
    """Inspect laptop specs, audio devices, and recommend Lite / Balanced / Advanced profile."""
    vm = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\") if platform.system() == "Windows" else psutil.disk_usage("/")
    total_ram_gb = round(vm.total / (1024 ** 3), 1)
    avail_ram_gb = round(vm.available / (1024 ** 3), 1)
    free_disk_gb = round(disk.free / (1024 ** 3), 1)
    cores_phys = psutil.cpu_count(logical=False) or 1
    cores_log = psutil.cpu_count(logical=True) or 1

    ollama_path = shutil.which("ollama")
    tesseract_path = shutil.which("tesseract")
    bench_ms = _micro_benchmark_ms()
    audio = _list_audio_devices()

    if total_ram_gb < 6.0:
        profile = "Lite"
        tier = "lightweight"
        recommended_ollama = "Optional: qwen2.5:0.5b (~400 MB, slow on <6 GB RAM)"
        recommendation = (
            "Recommended profile: LITE. Is laptop me 3.8 GB RAM hai — local heavy LLM hang kar dega. "
            "Best smooth setup: typed + push-to-talk + SQLite FTS5 doc search + FREE Gemini API (optional)."
        )
    elif total_ram_gb < 14.0:
        profile = "Balanced"
        tier = "mid"
        recommended_ollama = "llama3.2:3b or qwen2.5:3b (~2.0 GB disk, Apache-2.0 / Llama license)"
        recommendation = "Recommended profile: BALANCED. Local 3B Ollama model + FTS5 RAG badhiya chalega."
    else:
        profile = "Advanced"
        tier = "high"
        recommended_ollama = "qwen2.5:7b (~4.7 GB disk, Apache-2.0) + optional vision model"
        recommendation = "Recommended profile: ADVANCED. Strong RAM/CPU — local 7B+ LLM + Whisper + vision ready."

    optional_pkgs = {}
    for mod in (
        "openai", "playwright", "pyautogui", "edge_tts", "sounddevice",
        "speech_recognition", "pyttsx3", "pycaw", "pypdf", "pytesseract",
        "pywinauto", "faster_whisper", "openwakeword",
    ):
        try:
            __import__(mod)
            optional_pkgs[mod] = True
        except Exception:
            optional_pkgs[mod] = False

    return {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": sys.version.split()[0],
        "cpu_cores_physical": cores_phys,
        "cpu_cores_logical": cores_log,
        "ram_total_gb": total_ram_gb,
        "ram_available_gb": avail_ram_gb,
        "disk_free_gb": free_disk_gb,
        "cpu_bench_ms": bench_ms,
        "audio_devices": audio,
        "ollama_installed": bool(ollama_path),
        "tesseract_installed": bool(tesseract_path),
        "recommended_profile": profile,
        "tier": tier,
        "recommended_ollama_model": recommended_ollama,
        "recommendation": recommendation,
        "packages": optional_pkgs,
    }


def format_report(info: dict[str, Any]) -> str:
    lines = [
        "=== JARVIS Hardware Compatibility & Profile Report ===",
        f"OS:                  {info['os']}",
        f"Python:              {info['python']}",
        f"CPU Cores:           {info['cpu_cores_physical']} physical / {info['cpu_cores_logical']} logical",
        f"Micro-Benchmark:     {info['cpu_bench_ms']} ms",
        f"RAM:                 {info['ram_total_gb']} GB total ({info['ram_available_gb']} GB available)",
        f"Disk Free:           {info['disk_free_gb']} GB",
        f"Default Profile:     {info['recommended_profile'].upper()} (switchable: Lite / Balanced / Advanced)",
        f"Ollama:              {'Installed' if info['ollama_installed'] else 'Not installed'}",
        f"Tesseract OCR:       {'Installed' if info['tesseract_installed'] else 'Not installed (Windows built-in OCR fallback active)'}",
        f"Audio Inputs:        {', '.join(info['audio_devices']['inputs']) or 'None detected'}",
        f"Audio Outputs:       {', '.join(info['audio_devices']['outputs']) or 'None detected'}",
        f"Local Model Advice:  {info['recommended_ollama_model']}",
        f"Summary:             {info['recommendation']}",
        "Packages:",
    ]
    for pkg, ok in info["packages"].items():
        lines.append(f"  - {pkg:20s}: {'OK' if ok else 'OPTIONAL/MISSING'}")
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_report(check_hardware()))
