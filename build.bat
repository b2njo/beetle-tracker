@echo off
echo Installing build dependencies...
pip install pyinstaller requests pytesseract mss pillow

echo Building BeeSwarmTracker.exe...
pyinstaller --noconsole --onefile --name "BeeSwarmTracker" client.py

echo Building Uninstall_BeeSwarmTracker.exe...
pyinstaller --noconsole --onefile --name "Uninstall_BeeSwarmTracker" uninstall.py

echo.
echo Build complete! Both files are in the "dist" folder:
echo   - dist\BeeSwarmTracker.exe
echo   - dist\Uninstall_BeeSwarmTracker.exe
pause
