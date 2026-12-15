# 로컬 개발 서버 실행 (Windows). Docker 없이 SQLite 로 동작.
#   최초 1회: pip install uv ; cd backend ; uv sync ; uv run laughtale create-user <아이디> --admin ; cd ..\web ; npm install
$root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; uv run uvicorn laughtale.api.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\web'; npm run dev"
Write-Host "API http://localhost:8000/api/docs  /  화면 http://localhost:5173"
