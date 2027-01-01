@echo off
REM Stop SysVision from starting by itself on Windows. Your copy of the program stays.
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\SysVision.cmd" 2>nul
del "%USERPROFILE%\Desktop\SysVision.url" 2>nul
del "%USERPROFILE%\Desktop\SysVision.lnk" 2>nul
powershell -NoProfile -Command "$d=[Environment]::GetFolderPath('Desktop'); Remove-Item -ErrorAction SilentlyContinue (Join-Path $d 'SysVision.lnk'),(Join-Path $d 'SysVision.url')"
echo SysVision will no longer start by itself. Restart Windows to stop the copy that is running now.
pause
