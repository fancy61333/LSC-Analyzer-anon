@echo off
REM ---------------------------------------------------------------
REM LSC Analyzer - Windows build script
REM Run from the project root (the folder containing this file).
REM Produces: dist\LSC-Analyzer\LSC-Analyzer.exe
REM ---------------------------------------------------------------

setlocal

IF NOT EXIST ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv .venv
)

echo Installing build dependencies...
".venv\Scripts\python.exe" -m pip install PySide6 PyInstaller

REM The graded inventory is packed into a compressed blob and staged in
REM build_data\ together with the public data files. Pointing PyInstaller at
REM data\ would copy the raw CSV into the bundle, which is exactly what must
REM not happen - see tools\pack_inventory.py.
echo Staging data files...
".venv\Scripts\python.exe" tools\pack_inventory.py
IF ERRORLEVEL 1 (
    echo BUILD FAILED: could not stage the data files
    exit /b 1
)

echo Clearing bytecode caches...
REM --add-data "core;core" copies the whole directory, stale .pyc files
REM included. A .pyc left over from before the rename still carries the
REM former metric name in its file name and in its docstrings, and it ships
REM inside the bundle where no amount of source-cleaning reaches it.
for /d /r %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"
del /s /q *.pyc 2>nul

echo Building...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed ^
    --name "LSC-Analyzer" ^
    --add-data "build_data;data" ^
    --add-data "core;core" ^
    --hidden-import "lsc" ^
    --distpath "dist" ^
    --workpath "build" ^
    --specpath "." ^
    "gui\app.py"

IF ERRORLEVEL 1 (
    echo BUILD FAILED
    exit /b 1
)

echo.
echo Build succeeded: dist\LSC-Analyzer\LSC-Analyzer.exe
echo Self-checking the bundle...
"dist\LSC-Analyzer\LSC-Analyzer.exe" --selftest
type "%TEMP%\lsc_selftest.txt"

endlocal
