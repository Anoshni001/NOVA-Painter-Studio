@echo off
cd /d "%~dp0"
set "WEBVIEW2_USER_DATA_FOLDER=%CD%\Studio\Profile"
start "" "%CD%\Studio\nova-painter-studio.exe" "%CD%\Studio"
