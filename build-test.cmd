@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "PY=src\build\phase-test\venv\Scripts\python.exe"
where uv >nul 2>nul || (
    echo Install uv for Windows first, then run build-test.cmd again.
    goto failed
)
if not exist "%PY%" (
    uv venv --python 3.14 src\build\phase-test\venv || goto failed
)
uv pip install --python "%PY%" -r src\requirements.txt pyinstaller==6.22.3 || goto failed
"%PY%" -u tools\build_phase_test.py %* || goto failed
popd
exit /b 0

:failed
popd
echo Artisan Phase Test build failed. See the error above.
if "%~1"=="" pause
exit /b 1
