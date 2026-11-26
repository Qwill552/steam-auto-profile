@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo   Steam Auto Profile - Local Studio
echo ============================================
echo.

set "PY_CMD="
where python >NUL 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
) else (
    where py >NUL 2>&1
    if not errorlevel 1 (
        py -3 --version >NUL 2>&1
        if not errorlevel 1 set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [ERROR] Python 3.11+ not found in PATH.
    echo Please install Python from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

%PY_CMD% -c "import importlib.util as u, sys; mods=['fastapi','uvicorn','httpx','numpy','PIL']; ok=all(u.find_spec(m) for m in mods) and bool(u.find_spec('python_multipart') or u.find_spec('multipart')); sys.exit(0 if ok else 1)" >NUL 2>&1
if errorlevel 1 (
    echo [INFO] Missing required Python packages ^(requirements.txt^).
    set "ANS_PIP=Y"
    set /p "ANS_PIP=Install Python dependencies now? [Y/n]: "
    if /i "%ANS_PIP%"=="n" (
        echo [CANCELLED] Cannot start without required Python packages.
        pause
        exit /b 1
    )
    if /i "%ANS_PIP%"=="no" (
        echo [CANCELLED] Cannot start without required Python packages.
        pause
        exit /b 1
    )
    echo [INFO] Installing dependencies from backend\requirements.txt...
    %PY_CMD% -m pip install -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERROR] Failed to install Python dependencies.
        pause
        exit /b 1
    )
    echo.
)

set "HAS_FFMPEG=1"
where ffmpeg >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"
where ffprobe >NUL 2>&1
if errorlevel 1 set "HAS_FFMPEG=0"

if "%HAS_FFMPEG%"=="0" (
    echo [WARNING] FFmpeg / FFprobe not found in PATH. Rendering and loop search require FFmpeg.
    where winget >NUL 2>&1
    if not errorlevel 1 (
        set "ANS_FF=N"
        set /p "ANS_FF=Install FFmpeg via winget ^(Gyan.FFmpeg^) now? [y/N]: "
        if /i "%ANS_FF%"=="y" (
            winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
            echo [INFO] If FFmpeg was just installed, restart this script or terminal so PATH updates.
        )
    ) else (
        echo [INFO] Download FFmpeg from https://www.gyan.dev/ffmpeg/builds/ and add its bin folder to PATH.
    )
    echo.
)

%PY_CMD% -m backend.run
if errorlevel 1 pause
