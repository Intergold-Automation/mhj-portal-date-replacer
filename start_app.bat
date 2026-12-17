@echo off
cd /d "%~dp0"
python_env\python.exe -m streamlit run app.py
pause