@echo off
echo Installing required packages...
pip install pyinstaller requests pytesseract mss pillow discord.py

echo Generating Boss Tracker icon...
python -c "import client_gui; client_gui.ensure_app_icon()"

echo Building BossTracker.exe...
pyinstaller --noconfirm --onefile --windowed --icon=boss_tracker.ico --name "BossTracker" client.py

echo Building Uninstall_BossTracker.exe...
pyinstaller --noconfirm --onefile --windowed --icon=boss_tracker.ico --name "Uninstall_BossTracker" uninstall.py

echo.
echo ========================================================
echo Build complete! Your .exe files are in the "dist" folder:
echo   - dist\BossTracker.exe
echo   - dist\Uninstall.exe
echo ========================================================
pause
