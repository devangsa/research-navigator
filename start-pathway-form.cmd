@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m streamlit run pathway_form.py --server.address 127.0.0.1 --server.port 8502 --browser.gatherUsageStats false
