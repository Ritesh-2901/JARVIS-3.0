"""System monitoring (psutil), volume, brightness, and power controls."""

from __future__ import annotations

import ctypes
import os
import platform
import subprocess
import time
from typing import Any

import psutil

from jarvis.security import confirmation_manager, emergency_stop

# Track network delta for live upload/download speeds
_last_net = {"bytes_sent": 0, "bytes_recv": 0, "ts": 0.0}


def _format_uptime(seconds: float) -> str:
    secs = int(max(0, seconds))
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    return f"{hours}h {minutes}m"


def get_system_stats() -> dict[str, Any]:
    """Return real-time CPU, RAM, disk, battery, network, and uptime stats."""
    cpu_percent = psutil.cpu_percent(interval=0.1)
    cpu_count_logical = psutil.cpu_count(logical=True) or 0
    cpu_count_physical = psutil.cpu_count(logical=False) or 0

    mem = psutil.virtual_memory()
    disk_path = "C:\\" if os.name == "nt" else "/"
    disk = psutil.disk_usage(disk_path)

    battery_info: dict[str, Any] = {
        "present": False,
        "percent": None,
        "plugged": None,
        "secs_left": None,
    }
    try:
        bat = psutil.sensors_battery()
        if bat is not None:
            battery_info = {
                "present": True,
                "percent": round(bat.percent, 1),
                "plugged": bool(bat.power_plugged),
                "secs_left": int(bat.secsleft) if bat.secsleft not in (psutil.POWER_TIME_UNKNOWN, psutil.POWER_TIME_UNLIMITED) else None,
            }
    except Exception:
        pass

    net = psutil.net_io_counters()
    now = time.time()
    up_kbps = 0.0
    down_kbps = 0.0
    if _last_net["ts"] > 0:
        dt = max(0.1, now - _last_net["ts"])
        up_kbps = round(max(0, net.bytes_sent - _last_net["bytes_sent"]) / 1024.0 / dt, 1)
        down_kbps = round(max(0, net.bytes_recv - _last_net["bytes_recv"]) / 1024.0 / dt, 1)
    _last_net["bytes_sent"] = net.bytes_sent
    _last_net["bytes_recv"] = net.bytes_recv
    _last_net["ts"] = now

    boot_time = psutil.boot_time()
    uptime_sec = now - boot_time

    return {
        "cpu_percent": round(cpu_percent, 1),
        "cpu_cores_logical": cpu_count_logical,
        "cpu_cores_physical": cpu_count_physical,
        "ram_percent": round(mem.percent, 1),
        "ram_used_gb": round(mem.used / (1024**3), 2),
        "ram_total_gb": round(mem.total / (1024**3), 2),
        "ram_available_gb": round(mem.available / (1024**3), 2),
        "disk_percent": round(disk.percent, 1),
        "disk_used_gb": round(disk.used / (1024**3), 1),
        "disk_total_gb": round(disk.total / (1024**3), 1),
        "disk_free_gb": round(disk.free / (1024**3), 1),
        "battery": battery_info,
        "net_up_kbps": up_kbps,
        "net_down_kbps": down_kbps,
        "uptime": _format_uptime(uptime_sec),
        "platform": f"{platform.system()} {platform.release()}",
        "hostname": platform.node(),
        "timestamp": now,
    }


def get_top_processes(limit: int = 8, sort_by: str = "memory") -> dict[str, Any]:
    """List top resource-consuming processes."""
    procs: list[dict[str, Any]] = []
    for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent", "memory_info"]):
        try:
            info = p.info
            mem_mb = (info["memory_info"].rss / (1024**2)) if info.get("memory_info") else 0.0
            procs.append(
                {
                    "pid": info["pid"],
                    "name": info["name"] or "unknown",
                    "cpu_percent": round(info.get("cpu_percent") or 0.0, 1),
                    "memory_percent": round(info.get("memory_percent") or 0.0, 1),
                    "memory_mb": round(mem_mb, 1),
                }
            )
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    key = "cpu_percent" if sort_by.lower() == "cpu" else "memory_percent"
    procs.sort(key=lambda x: x[key], reverse=True)
    return {"success": True, "sort_by": sort_by, "processes": procs[: max(1, min(limit, 30))]}


# --- Volume Control (pycaw COM with SendInput fallback) ---
def _get_volume_interface():
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    devices = AudioUtilities.GetSpeakers()
    if hasattr(devices, "EndpointVolume"):
        return devices.EndpointVolume
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


def _press_vk(vk_code: int, times: int = 1) -> None:
    KEYEVENTF_KEYUP = 0x0002
    for _ in range(times):
        ctypes.windll.user32.keybd_event(vk_code, 0, 0, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)


def get_volume() -> dict[str, Any]:
    try:
        vol = _get_volume_interface()
        level = int(round(vol.GetMasterVolumeLevelScalar() * 100))
        muted = bool(vol.GetMute())
        return {"success": True, "volume": level, "muted": muted}
    except Exception as exc:
        return {"success": False, "error": f"Could not read volume: {exc}"}


def set_volume(level: int) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    level = max(0, min(100, int(level)))
    try:
        vol = _get_volume_interface()
        vol.SetMute(0, None)
        vol.SetMasterVolumeLevelScalar(level / 100.0, None)
        return {"success": True, "volume": level, "message": f"Volume set to {level}%."}
    except Exception:
        # Fallback: reset to 0 then step up via Windows media keys (2% per press)
        try:
            VK_VOLUME_DOWN = 0xAE
            VK_VOLUME_UP = 0xAF
            _press_vk(VK_VOLUME_DOWN, 50)
            _press_vk(VK_VOLUME_UP, int(round(level / 2)))
            return {"success": True, "volume": level, "message": f"Volume adjusted to ~{level}% (media key fallback)."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


def adjust_volume(delta: int) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        vol = _get_volume_interface()
        current = int(round(vol.GetMasterVolumeLevelScalar() * 100))
        target = max(0, min(100, current + int(delta)))
        vol.SetMasterVolumeLevelScalar(target / 100.0, None)
        return {"success": True, "previous": current, "volume": target, "message": f"Volume changed from {current}% to {target}%."}
    except Exception:
        try:
            vk = 0xAF if delta >= 0 else 0xAE
            steps = max(1, int(round(abs(delta) / 2)))
            _press_vk(vk, steps)
            return {"success": True, "delta": delta, "message": f"Adjusted volume by {delta:+d}%."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


def mute_volume(mute: bool = True) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        vol = _get_volume_interface()
        vol.SetMute(1 if mute else 0, None)
        return {"success": True, "muted": mute, "message": "Audio muted." if mute else "Audio unmuted."}
    except Exception:
        try:
            _press_vk(0xAD, 1)  # VK_VOLUME_MUTE toggle
            return {"success": True, "muted": mute, "message": "Toggled audio mute."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


# --- Brightness Control ---
def get_brightness() -> dict[str, Any]:
    try:
        import screen_brightness_control as sbc

        val = sbc.get_brightness()
        current = val[0] if isinstance(val, list) and val else val
        return {"success": True, "brightness": int(current)}
    except Exception:
        try:
            proc = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness",
                ],
                capture_output=True,
                text=True,
                timeout=8,
            )
            val = proc.stdout.strip()
            if proc.returncode == 0 and val:
                return {"success": True, "brightness": int(val.splitlines()[0].strip())}
            return {"success": False, "error": "External desktop monitor may not support WMI brightness control."}
        except Exception as exc:
            return {"success": False, "error": str(exc)}


def set_brightness(level: int) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    level = max(0, min(100, int(level)))
    try:
        import screen_brightness_control as sbc

        sbc.set_brightness(level)
        return {"success": True, "brightness": level, "message": f"Brightness set to {level}%."}
    except Exception:
        try:
            ps_cmd = f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})"
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0:
                return {"success": True, "brightness": level, "message": f"Brightness set to {level}%."}
            return {
                "success": False,
                "error": f"Brightness adjustment not supported on this display: {proc.stderr.strip() or 'No WMI monitor'}",
            }
        except Exception as exc:
            return {"success": False, "error": str(exc)}


# --- Power Controls ---
def lock_computer() -> dict[str, Any]:
    emergency_stop.check_or_raise()
    try:
        ctypes.windll.user32.LockWorkStation()
        return {"success": True, "message": "Computer locked."}
    except Exception as exc:
        return {"success": False, "error": f"Failed to lock workstation: {exc}"}


def restart_computer(confirmed: bool = False) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    if not confirmed:
        approved, reason = confirmation_manager.request(
            action="restart_computer",
            description="Restart the computer now? Unsaved work may be lost.",
            risk_level="high",
            details={"command": "shutdown /r /t 5"},
        )
        if not approved:
            return {"success": False, "cancelled": True, "message": f"Restart cancelled: {reason}"}
    try:
        subprocess.run(["shutdown", "/r", "/t", "5"], check=True)
        return {"success": True, "message": "System will restart in 5 seconds. Save any open work."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def shutdown_computer(confirmed: bool = False) -> dict[str, Any]:
    emergency_stop.check_or_raise()
    if not confirmed:
        approved, reason = confirmation_manager.request(
            action="shutdown_computer",
            description="Shut down the computer now? Unsaved work may be lost.",
            risk_level="high",
            details={"command": "shutdown /s /t 5"},
        )
        if not approved:
            return {"success": False, "cancelled": True, "message": f"Shutdown cancelled: {reason}"}
    try:
        subprocess.run(["shutdown", "/s", "/t", "5"], check=True)
        return {"success": True, "message": "System will shut down in 5 seconds."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def cancel_shutdown() -> dict[str, Any]:
    try:
        proc = subprocess.run(["shutdown", "/a"], capture_output=True, text=True)
        if proc.returncode == 0:
            return {"success": True, "message": "Scheduled shutdown/restart aborted."}
        return {"success": False, "message": "No scheduled shutdown/restart to abort."}
    except Exception as exc:
        return {"success": False, "error": str(exc)}
