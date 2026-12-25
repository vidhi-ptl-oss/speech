# Start VoxSense AI locally (Backend + Frontend) on Windows
$Root = Split-Path -Parent $PSScriptRoot
Write-Host "Starting VoxSense AI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\backend'; python -m uvicorn main:app --reload --port 8000"
Write-Host "Starting VoxSense AI Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev"
