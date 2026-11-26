@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo   Steam Auto Profile - Local Studio
echo ============================================
echo.

:find_python
set "PY_CMD="
python -c "import sys" >NUL 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto check_deps
)
py -3 -c "import sys" >NUL 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto check_deps
)

echo [INFO] Python 3.11+ is not installed.
where winget >NUL 2>&1
if errorlevel 1 (
    echo [ERROR] Please install Python 3.11+ from https://www.python.org/downloads/
    echo Check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

choice /C YN /N /M "Install Python 3.12 via winget now? [Y/N]: "
if errorlevel 2 exit /b 0

echo [INFO] Installing Python 3.12 via winget...
winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo [ERROR] Failed to install Python. Install manually from https://www.python.org/downloads/
    pause
    exit /b 1
)
call :refresh_path

python -c "import sys" >NUL 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    goto check_deps
)
py -3 -c "import sys" >NUL 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    goto check_deps
)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set "PY_CMD="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
    goto check_deps
)
echo [INFO] Python installed. Please reopen start.bat so PATH updates.
pause
exit /b 0

:check_deps
%PY_CMD% -c "import importlib.util as u, sys; mods=['fastapi','uvicorn','httpx','numpy','PIL']; ok=all(u.find_spec(m) for m in mods) and bool(u.find_spec('python_multipart') or u.find_spec('multipart')); sys.exit(0 if ok else 1)" >NUL 2>&1
if not errorlevel 1 goto check_ffmpeg

echo [INFO] Missing required Python packages (backend\requirements.txt).
choice /C YN /N /M "Install Python dependencies now? [Y/N]: "
if errorlevel 2 exit /b 0

echo [INFO] Installing dependencies from backend\requirements.txt...
%PY_CMD% -m pip install -r backend\requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python dependencies.
    pause
    exit /b 1
)
echo.

:check_ffmpeg
set "HAS_FFMPEG=1"
where ffmpeg >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"
where ffprobe >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"
if "%HAS_FFMPEG%"=="1" goto run_app

echo [INFO] FFmpeg / FFprobe is not installed (required for rendering and loop search).
where winget >NUL 2>&1
if errorlevel 1 (
    echo [ERROR] Download FFmpeg from https://www.gyan.dev/ffmpeg/builds/ and add its bin folder to PATH.
    pause
    exit /b 1
)

choice /C YN /N /M "Install FFmpeg via winget (Gyan.FFmpeg) now? [Y/N]: "
if errorlevel 2 exit /b 0

echo [INFO] Installing FFmpeg via winget...
winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo [ERROR] Failed to install FFmpeg.
    pause
    exit /b 1
)
call :refresh_path

set "HAS_FFMPEG=1"
where ffmpeg >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"
where ffprobe >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"
if "%HAS_FFMPEG%"=="0" (
    echo [INFO] FFmpeg installed. Please reopen start.bat so PATH updates.
    pause
    exit /b 0
)
echo.

:run_app
%PY_CMD% -m backend.run
if errorlevel 1 pause
exit /b 0

:refresh_path
for /f "delims=" %%P in ('powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')" 2^>NUL') do (
    set "PATH=%%P;%LOCALAPPDATA%\Microsoft\WinGet\Links"
)
goto :eof
