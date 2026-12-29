@echo off
setlocal
if not defined SHIYUN_PYTHON set "SHIYUN_PYTHON=python"
"%SHIYUN_PYTHON%" -B "%~dp0tools\pack\cli.py" %*
exit /b %errorlevel%
