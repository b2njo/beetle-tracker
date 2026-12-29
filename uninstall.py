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
CONFIG_FILE_NAME = "boss_tracker_config.json"
ICON_FILE_NAME = "boss_tracker.ico"


def remove_from_startup():
    key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, STARTUP_REG_NAME)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return True
    except Exception:
        return False


def stop_running_tracker():
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", MAIN_EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        time.sleep(1.0)
    except Exception:
        pass


def main():
    root = tk.Tk()
    root.withdraw()

    confirm = messagebox.askyesno(
        "Uninstall Boss Tracker",
        "Are you sure you want to completely uninstall Boss Tracker?\n\n"
        "This will:\n"
        "• Stop BossTracker.exe if it is running\n"
        "• Remove Boss Tracker from Windows Startup\n"
        "• Delete the program, saved config, and icon files"
    )
    if not confirm:
        return

    if getattr(sys, "frozen", False):
        current_exe = sys.executable
        target_dir = os.path.dirname(current_exe)
    else:
        current_exe = os.path.abspath(__file__)
        target_dir = os.path.dirname(current_exe)

    stop_running_tracker()
    remove_from_startup()

    for fname in [MAIN_EXE_NAME, CONFIG_FILE_NAME, ICON_FILE_NAME, "bss_tracker_config.json", "BeeSwarmTracker.exe"]:
        fpath = os.path.join(target_dir, fname)
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass

    local_tess = os.path.join(target_dir, "Tesseract-OCR")
    if os.path.isdir(local_tess):
        try:
            shutil.rmtree(local_tess, ignore_errors=True)
        except Exception:
            pass

    messagebox.showinfo(
        "Uninstall Complete",
        "Boss Tracker has been completely removed from your PC."
    )

    if getattr(sys, "frozen", False):
        cleanup_cmd = f'ping 127.0.0.1 -n 3 > nul & del /f /q "{current_exe}"'
        subprocess.Popen(
            ["cmd.exe", "/c", cleanup_cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
        )


if __name__ == "__main__":
    main()
