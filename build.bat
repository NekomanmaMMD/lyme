@echo off
chcp 65001 >nul

net session >nul 2>&1
if errorlevel 1 (
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

title LyME - EXE Build
cd /d "%~dp0"

echo.
echo =====================================================
echo  LyME v1.0 - EXE Build (GPLv3)
echo =====================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found.
    pause
    exit /b 1
)
echo [OK] Python found.

echo.
echo [1/4] Installing PyInstaller...
pip uninstall pyinstaller -y >nul 2>&1
pip install pyinstaller --force-reinstall --no-cache-dir
if errorlevel 1 (
    echo [ERROR] PyInstaller install failed.
    pause
    exit /b 1
)
echo [OK] PyInstaller ready.

echo.
echo [2/4] Checking ffmpeg.exe...
if exist ffmpeg.exe (
    echo [SKIP] ffmpeg.exe already exists.
) else (
    powershell -Command "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile 'ffmpeg-release-essentials.zip' -UseBasicParsing"
    if not exist ffmpeg-release-essentials.zip (
        echo [ERROR] Failed to download ffmpeg.
        pause
        exit /b 1
    )
    powershell -Command "Add-Type -Assembly 'System.IO.Compression.FileSystem'; $z = [System.IO.Compression.ZipFile]::OpenRead('ffmpeg-release-essentials.zip'); $entry = $z.Entries | Where-Object { $_.Name -eq 'ffmpeg.exe' } | Select-Object -First 1; if ($entry) { [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, 'ffmpeg.exe', $true) } else { Write-Host 'ffmpeg.exe not found in zip' }; $z.Dispose()"
    del /f ffmpeg-release-essentials.zip >nul 2>&1
    if not exist ffmpeg.exe (
        echo [ERROR] ffmpeg.exe extraction failed.
        pause
        exit /b 1
    )
    echo [OK] ffmpeg.exe ready.
)

echo.
echo [3/4] Building exe (clean build)...

if exist build rmdir /s /q build
if exist dist\start.exe del /f dist\start.exe
if exist start.spec del /f start.spec

pyinstaller --onefile --noconsole --name "start" --clean launcher.py
if errorlevel 1 (
    echo [ERROR] Build failed.
    pause
    exit /b 1
)
echo [OK] Build complete.

echo.
echo [4/4] Copying files to dist...
if not exist dist mkdir dist

copy /Y ffmpeg.exe dist\ >nul
echo [COPY] ffmpeg.exe

for %%F in (
    lyric-motion-editor.html
    lrc-maker.html
    plugin-sample-1.js
    plugin-sample-2.js
    LICENSE.txt
    LyME_Manual.pdf
) do (
    if exist "%~dp0%%F" (
        copy /Y "%~dp0%%F" dist\ >nul
        echo [COPY] %%F
    ) else if exist "%~dp0..\%%F" (
        copy /Y "%~dp0..\%%F" dist\ >nul
        echo [COPY] ..\%%F
    ) else (
        echo [SKIP] %%F not found
    )
)

echo.
echo =====================================================
echo  Done! Check dist folder.
echo  -> Run dist\start.exe to launch
echo =====================================================
echo.
pause
