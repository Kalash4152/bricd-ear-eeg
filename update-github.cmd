@echo off
setlocal
pushd "%~dp0" || exit /b 1
python scripts/update_github.py
set "publish_exit=%ERRORLEVEL%"
popd
exit /b %publish_exit%
