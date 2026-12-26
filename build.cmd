@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist "build\logs" mkdir "build\logs"
set "LOG=build\logs\one-click.log"
echo [Shiyun] Generating art, checking the stage and building the Android probe...
echo [Shiyun] Log: %CD%\%LOG%
call ".\gradlew.bat" --no-daemon --console=plain %* :app:testProbeUnitTest :app:assembleProbe > "%LOG%" 2>&1
set "RC=%ERRORLEVEL%"
>> "%LOG%" echo EXIT=%RC%
if not "%RC%"=="0" (
    type "%LOG%"
    echo [Shiyun] Build failed. See %LOG%.
) else (
    echo [Shiyun] APK: %CD%\app\build\outputs\apk\probe\app-probe.apk
)
popd
exit /b %RC%
