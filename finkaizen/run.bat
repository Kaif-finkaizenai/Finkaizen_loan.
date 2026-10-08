@echo off
cd /d %~dp0
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate.bat
python -m pip install -q -r requirements.txt
echo.
echo Starting FINKAIZEN... your browser will open at http://localhost:8501
python -m streamlit run app.py
pause
