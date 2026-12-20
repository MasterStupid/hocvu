@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>nul
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
cd /d "%~dp0"

set "PYTHON_EXE="
for /f "delims=" %%P in ('where python 2^>nul') do if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
if defined PYTHON_EXE goto start

for /d %%D in ("%LocalAppData%\Programs\Python\Python3*" "%LocalAppData%\Python\pythoncore-3*") do (
    if not defined PYTHON_EXE if exist "%%~fD\python.exe" set "PYTHON_EXE=%%~fD\python.exe"
)
if not defined PYTHON_EXE goto no_python

:start
rem Auto-enable Hybrid E5-Small semantic retrieval when the model weights are
rem already cached locally; fall back to instant offline BM25 only when uncached.
if not defined HV_SEMANTIC (
    for /f "usebackq delims=" %%S in (`"%PYTHON_EXE%" -c "import pathlib; h=pathlib.Path.home()/'.cache/huggingface/hub'; m=pathlib.Path('data/models'); ok=any(p.exists() for p in [m/'multilingual-e5-small', h/'models--intfloat--multilingual-e5-small']); print('1' if ok else '0')" 2^>nul`) do set "HV_SEMANTIC=%%S"
)
if not defined HV_SEMANTIC set "HV_SEMANTIC=0"
if not defined HV_STORAGE_BACKEND set "HV_STORAGE_BACKEND=local"

rem Serve the compiled React Voice Assistant UI when available.
if not defined HV_UI_DIR (
    if exist "%~dp0artifacts\hocvu\dist\public\index.html" (
        set "HV_UI_DIR=%~dp0artifacts\hocvu\dist\public"
    )
)

rem Default admin password for /documents is hocvu@2026 unless overridden by HV_API_TOKEN in .env.

echo Starting HocVu AI (RAG + Voice Assistant) at http://127.0.0.1:8000 ...
echo Keep this window open while using the project. Press Ctrl+C to stop.
"%PYTHON_EXE%" manage.py serve --open %*
if not errorlevel 1 goto end
echo.
echo Server could not start. For first-time setup run:
echo python -m pip install -r requirements.txt
pause
goto end

:no_python
echo Python was not found. Install Python 3.10 or newer.
pause

:end
endlocal
