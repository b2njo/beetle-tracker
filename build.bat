@echo off
echo Installing required packages...
pip install pyinstaller requests pytesseract mss pillow pystray discord.py

echo Building Uninstall.exe...
pyinstaller --noconfirm --onefile --windowed --icon assets\boss_tracker.ico --version-file=version_info.txt --uac-admin --name "Uninstall" uninstall.py

echo Building BossTracker.exe...
pyinstaller --noconfirm --onefile --windowed --icon assets\boss_tracker.ico --version-file=version_info.txt --add-data "dist\Uninstall.exe;." --add-data "assets;assets" --name "BossTracker" client.py

echo Building BossTrackerSetup.exe...
pyinstaller --noconfirm --onefile --icon assets\boss_tracker.ico --version-file=version_info.txt --name "BossTrackerSetup" installer.py

echo.
echo ========================================================
echo Build complete! Give users dist\BossTrackerSetup.exe
echo Upload BossTracker.exe and Uninstall.exe to the GitHub release
echo ========================================================
pause
