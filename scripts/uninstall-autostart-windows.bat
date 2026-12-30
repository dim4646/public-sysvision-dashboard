@echo off
REM Stop SysVision from starting by itself on Windows. Your copy of the program stays.
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\SysVision.cmd" 2>nul
del "%USERPROFILE%\Desktop\SysVision.url" 2>nul
echo SysVision will no longer start by itself. Restart Windows to stop the copy that is running now.
pause
