import os
import sys
import time
import shutil
import subprocess
import winreg
import tkinter as tk
from tkinter import messagebox

STARTUP_REG_NAME = "BossTrackerBSS"
MAIN_EXE_NAME = "BossTracker.exe"
UNINSTALL_EXE_NAME = "Uninstall.exe"


def remove_from_startup():
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, STARTUP_REG_NAME)
        winreg.CloseKey(key)
    except Exception:
        pass


def stop_running_tracker():
    try:
        subprocess.run(["taskkill", "/F", "/IM", MAIN_EXE_NAME], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        time.sleep(1.0)
    except Exception:
        pass


def get_target_dirs():
    # Only Boss Tracker's own folders, never the folder the uninstaller runs from
    pf_base = os.environ.get("ProgramFiles") or r"C:\Program Files"
    bases = [pf_base, os.environ.get("LOCALAPPDATA")]
    dirs = [os.path.join(b, "Boss Tracker") for b in bases if b]
    return [d for d in dirs if os.path.isdir(d)]


def main():
    root = tk.Tk()
    root.withdraw()
    if not messagebox.askyesno(
        "Uninstall Boss Tracker",
        "Are you sure you want to completely uninstall Boss Tracker?\n\n"
        "This will:\n"
        "• Stop BossTracker.exe if it is running\n"
        "• Remove Boss Tracker from Windows Startup\n"
        "• Delete Boss Tracker files, config, and Icons"
    ):
        return

    current_exe = sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)
    stop_running_tracker()
    remove_from_startup()

    files = [MAIN_EXE_NAME, UNINSTALL_EXE_NAME, "boss_tracker_config.json", "boss_tracker.ico",
             "bss_tracker_config.json", "pending_kills.json", "local_timers.json", "ocr_preview.png",
             "BeeSwarmTracker.exe", "Uninstall_BossTracker.exe"]
    for target in get_target_dirs():
        for name in files:
            path = os.path.join(target, name)
            if os.path.exists(path) and os.path.abspath(path) != os.path.abspath(current_exe):
                try:
                    os.remove(path)
                except Exception:
                    pass
        for name in ["Icons", "Tesseract-OCR", "boss_icons"]:
            shutil.rmtree(os.path.join(target, name), ignore_errors=True)
        try:
            os.rmdir(target)
        except OSError:
            pass

    try:
        os.remove(os.path.join(os.path.expanduser("~"), "Downloads", "Boss Tracker.lnk"))
    except OSError:
        pass

    messagebox.showinfo("Uninstall Complete",
                        "Boss Tracker was removed. If BossTracker.exe is still in your download folder, delete it.")

    # a running exe cannot delete itself, so finish after it closes
    folder = os.path.dirname(current_exe)
    if getattr(sys, "frozen", False) and folder in get_target_dirs():
        subprocess.Popen(f'cmd /s /c "ping 127.0.0.1 -n 4 >nul & del /f /q "{current_exe}" & rmdir "{folder}""',
                         creationflags=subprocess.CREATE_NO_WINDOW)


if __name__ == "__main__":
    main()
