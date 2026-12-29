import os
import sys
import time
import shutil
import winreg
import subprocess
import tkinter as tk
from tkinter import messagebox

STARTUP_REG_NAME = "BeeSwarmBossTracker"
TARGET_EXE_NAME = "BeeSwarmTracker.exe"
CONFIG_FILE_NAME = "bss_tracker_config.json"


def get_app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def remove_startup_registry():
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


def kill_running_tracker():
    try:
        subprocess.run(
            ["taskkill", "/F", "/IM", TARGET_EXE_NAME],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW
        )
        time.sleep(0.5)
    except Exception:
        pass


def schedule_self_cleanup(app_dir, self_exe_path):
    if not getattr(sys, "frozen", False):
        return

    cmd = (
        f'ping 127.0.0.1 -n 3 > nul & '
        f'del /f /q "{self_exe_path}" > nul 2>&1 & '
        f'rmdir /q "{app_dir}" > nul 2>&1'
    )
    subprocess.Popen(
        ["cmd.exe", "/c", cmd],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
    )


def perform_uninstall():
    app_dir = get_app_dir()
    tracker_exe = os.path.join(app_dir, TARGET_EXE_NAME)
    config_file = os.path.join(app_dir, CONFIG_FILE_NAME)
    bundled_tess = os.path.join(app_dir, "Tesseract-OCR")

    kill_running_tracker()
    reg_ok = remove_startup_registry()

    removed_items = []
    for path in (tracker_exe, config_file):
        if os.path.exists(path):
            try:
                os.remove(path)
                removed_items.append(os.path.basename(path))
            except Exception as e:
                messagebox.showerror("Uninstall Error", f"Could not delete {os.path.basename(path)}:\n{e}")
                return

    if os.path.isdir(bundled_tess):
        try:
            shutil.rmtree(bundled_tess)
            removed_items.append("Tesseract-OCR folder")
        except Exception:
            pass

    summary = (
        "✅ Bee Swarm Boss Tracker has been completely uninstalled!\n\n"
        f"• Windows Auto-Start entry: {'Removed' if reg_ok else 'Not found'}\n"
        f"• Files removed: {', '.join(removed_items) if removed_items else 'All tracker files cleaned'}\n\n"
        "This uninstaller will now remove itself."
    )
    messagebox.showinfo("Uninstall Complete", summary)

    if getattr(sys, "frozen", False):
        schedule_self_cleanup(app_dir, sys.executable)

    root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()

    confirm = messagebox.askyesno(
        "Uninstall Bee Swarm Boss Tracker",
        "Are you sure you want to completely uninstall Bee Swarm Boss Tracker?\n\n"
        "This will:\n"
        "• Stop the tracker if it is running\n"
        "• Remove it from Windows Auto-Start\n"
        "• Delete BeeSwarmTracker.exe and your saved config file"
    )

    if confirm:
        perform_uninstall()
    else:
        root.destroy()
