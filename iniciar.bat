@echo off
cd /d "%~dp0"
rem Cria o ambiente com Python 3.12 (se nao achar, usa o Python padrao do computador)
if not exist .venv (
  py -3.12 -m venv .venv 2>nul || python -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt -q
streamlit run app.py
