import ctypes
import os
import subprocess
import sys
import requests

APP_DIR = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Boss Tracker")
RELEASE = "https://github.com/b2njo/bss-boss-tracker/releases/latest/download/"
FILES = ["BossTracker.exe", "Uninstall.exe"]
MAIN = os.path.join(APP_DIR, FILES[0])
TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def missing():
    return [f for f in FILES if not os.path.exists(os.path.join(APP_DIR, f))]


def ps(command):
    subprocess.run(["powershell", "-NoProfile", "-Command", command], check=True)


def quote(text):
    return "'" + text.replace("'", "''") + "'"


def install():
    """Runs as administrator."""
    os.makedirs(APP_DIR, exist_ok=True)
    for name in missing():
        print(f"Downloading {name}...")
        path = os.path.join(APP_DIR, name)
        r = requests.get(RELEASE + name, timeout=120)
        r.raise_for_status()
        with open(path + ".part", "wb") as f:
            f.write(r.content)
        os.replace(path + ".part", path)
    # the app runs without admin rights but must save data and update itself here
    subprocess.run(["icacls", APP_DIR, "/grant", "*S-1-5-32-545:(OI)(CI)M"], check=True)
    if not os.path.exists(TESSERACT):
        print("Installing Tesseract OCR...")
        try:
            subprocess.run(["winget", "install", "-e", "--id", "UB-Mannheim.TesseractOCR",
                            "--accept-package-agreements", "--accept-source-agreements"], check=True)
        except Exception as e:
            print(f"Tesseract could not be installed ({e}). Automatic logging stays off.")
            input("Press Enter to continue...")


def make_shortcut():
    link = os.path.join(os.path.expanduser("~"), "Downloads", "Boss Tracker.lnk")
    ps(f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({quote(link)});"
       f"$s.TargetPath={quote(MAIN)};$s.Save()")


def main():
    try:
        if "--install" in sys.argv:
            return install()
        if missing() or not os.path.exists(TESSERACT):
            ps(f"Start-Process -FilePath {quote(sys.executable)} -ArgumentList '--install' -Verb RunAs -Wait")
            if missing():
                raise RuntimeError("Installation did not finish.")
            make_shortcut()
        subprocess.Popen(["explorer.exe", MAIN])  # opens without admin rights
    except Exception as e:
        ctypes.windll.user32.MessageBoxW(None, str(e), "Boss Tracker Setup", 0x10)


if __name__ == "__main__":
    main()
