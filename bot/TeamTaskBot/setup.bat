@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo === TeamTaskBot setup ===

where py >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.11+ from https://www.python.org/downloads/
  echo Check "Add python.exe to PATH" during install, then run this file again.
  pause
  exit /b 1
)

if not exist .venv py -m venv .venv
call .venv\Scripts\activate
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Package install failed.
  pause
  exit /b 1
)

if exist .env goto done

echo.
set /p TOKEN=Paste your Discord bot token and press Enter: 
set /p CH=Paste your report channel ID and press Enter: 
> .env echo DISCORD_TOKEN=!TOKEN!
>> .env echo REPORT_CHANNEL_ID=!CH!
echo .env created.

:done
echo.
echo Setup finished. Double-click start.bat to run the bot.
pause
