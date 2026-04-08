@echo off
setlocal enabledelayedexpansion
title Social Attribution Engine - Launcher
cd /d "%~dp0"

echo ============================================
echo   Social Attribution Engine - Launcher
echo ============================================
echo.

REM Step 1: Check .env
if not exist ".env" (
    echo [1/6] .env not found - copying from .env.example ...
    copy ".env.example" ".env" >nul
    echo       Created .env - edit it with your API keys before running again.
    echo.
    pause
    exit /b 1
) else (
    echo [1/6] .env found.
)

REM Step 2: Start Docker PostgreSQL
echo [2/6] Starting PostgreSQL via Docker Compose ...
docker-compose up -d 2>nul
if !errorlevel! neq 0 (
    echo.
    echo       ERROR: Docker Compose failed.
    echo       Make sure Docker Desktop is running, then try again.
    echo.
    pause
    exit /b 1
)

REM Wait for PostgreSQL to be ready
echo       Waiting for PostgreSQL to be ready ...
set retries=0
:wait_pg
timeout /t 2 /nobreak >nul
docker-compose exec -T postgres pg_isready -U postgres >nul 2>&1
if !errorlevel! equ 0 goto pg_ready
set /a retries+=1
if !retries! lss 15 goto wait_pg
echo       ERROR: PostgreSQL did not become ready in time.
pause
exit /b 1
:pg_ready
echo       PostgreSQL is ready.

REM Step 3: Install Python dependencies
echo [3/6] Installing Python dependencies ...
pip install -r requirements.txt --quiet
if !errorlevel! neq 0 (
    echo       ERROR: pip install failed. Make sure Python is installed and on PATH.
    pause
    exit /b 1
)
echo       Python dependencies installed.

REM Step 4: Initialize database schema
echo [4/6] Initializing database schema ...
python scripts\init_db.py
if !errorlevel! neq 0 (
    echo       ERROR: Database initialization failed.
    pause
    exit /b 1
)

REM Step 5: Install frontend dependencies
echo [5/6] Setting up frontend ...
if not exist "frontend\node_modules" (
    echo       Installing npm packages ...
    cd frontend
    call npm install
    cd ..
) else (
    echo       node_modules already present - skipping npm install.
)

REM Step 6: Launch all services
echo [6/6] Launching services ...
echo.
echo       LinkedIn Sim: http://localhost:8001
echo       Backend API:  http://localhost:8000
echo       Frontend UI:  http://localhost:5173
echo       Health check: http://localhost:8000/health
echo.
echo       Press Ctrl+C in any window to stop that service.
echo ============================================
echo.

start "LinkedIn Simulator" cmd /k "cd /d "%~dp0" && uvicorn linkedin_sim.server:app --host 0.0.0.0 --port 8001"

timeout /t 2 /nobreak >nul

start "SAE Backend API" cmd /k "cd /d "%~dp0" && uvicorn app.orchestration.api:app --reload --host 0.0.0.0 --port 8000"

start "SAE Frontend" cmd /k "cd /d "%~dp0frontend" && npm run dev"

timeout /t 4 /nobreak >nul
start "" http://localhost:5173

echo All services launched. You can close this window.
echo.
pause
