@echo off
REM Optional: remove leftover Streamlit files from ui/ after extracting this update.
REM The app does not need this, but it keeps ui/ clean. Safe to run twice.
python "%~dp0update.py"
exit /b 0
