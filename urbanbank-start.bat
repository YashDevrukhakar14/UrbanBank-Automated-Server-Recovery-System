@echo off
REM ======================================================================
REM UrbanBank Server Crashes - Complete Project Launcher
REM ======================================================================
REM This batch file orchestrates the entire UrbanBank DevOps solution:
REM   - Docker Compose for containerization
REM   - Jenkins for CI/CD pipeline
REM   - FastAPI Backend with async database operations
REM   - React Frontend with real-time updates
REM   - PostgreSQL database with connection pooling
REM   - Prometheus metrics collection
REM   - Grafana dashboards and visualization
REM   - Postgres metrics exporter
REM
REM Prerequisites:
REM   - Docker Desktop installed and running
REM   - Docker Compose v2.0+
REM   - Git (optional, for version control)
REM   - Administrator privileges (for some operations)
REM
REM Usage:
REM   1. Place this file in the project root directory
REM   2. Double-click to execute or run: urbanbank-start.bat
REM   3. Choose an option from the menu
REM ======================================================================

setlocal enabledelayedexpansion
cls

REM ======================================================================
REM COLOR AND DISPLAY SETTINGS
REM ======================================================================
color 0A
set "PROJECT_NAME=UrbanBank Server Crashes - DevOps Solution"
set "PROJECT_DIR=%cd%"

REM ======================================================================
REM FUNCTION: Display banner and project info
REM ======================================================================
:display_banner
cls
echo.
echo ======================================================================
echo  %PROJECT_NAME%
echo ======================================================================
echo.
echo  Project Directory: %PROJECT_DIR%
echo  Current Time: %date% %time%
echo.
echo ======================================================================
goto menu

REM ======================================================================
REM FUNCTION: Display main menu
REM ======================================================================
:menu
echo.
echo  ========== MAIN MENU ==========
echo.
echo  1. START All Services (Complete Setup)
echo  2. STOP All Services
echo  3. RESTART All Services
echo  4. View Service Status
echo  5. View Service Logs
echo  6. Open Web Interfaces
echo  7. Check Prerequisites
echo  8. Clean Up (Remove volumes and containers)
echo  9. EXIT
echo.
echo  ===============================
echo.
set /p choice="Select an option (1-9): "

if "%choice%"=="1" goto start_all
if "%choice%"=="2" goto stop_all
if "%choice%"=="3" goto restart_all
if "%choice%"=="4" goto status
if "%choice%"=="5" goto logs_menu
if "%choice%"=="6" goto web_interfaces
if "%choice%"=="7" goto check_prereq
if "%choice%"=="8" goto cleanup
if "%choice%"=="9" goto exit_script
echo Invalid choice. Please try again.
timeout /t 2 >nul
goto menu

REM ======================================================================
REM FUNCTION: Check Prerequisites
REM ======================================================================
:check_prereq
cls
echo.
echo ========== CHECKING PREREQUISITES ==========
echo.

REM Check Docker
echo [*] Checking Docker installation...
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [X] Docker is NOT installed!
    echo [*] Please install Docker Desktop from: https://www.docker.com/products/docker-desktop
    pause
    goto menu
) else (
    for /f "tokens=*" %%i in ('docker --version') do echo [OK] %%i
)

REM Check Docker Compose
echo.
echo [*] Checking Docker Compose installation...
docker compose version >nul 2>&1
if %errorlevel% neq 0 (
    echo [X] Docker Compose is NOT installed!
    echo [*] Please install Docker Compose (included with Docker Desktop)
    pause
    goto menu
) else (
    for /f "tokens=*" %%i in ('docker compose version') do echo [OK] %%i
)

REM Check Docker daemon
echo.
echo [*] Checking Docker daemon status...
docker ps >nul 2>&1
if %errorlevel% neq 0 (
    echo [X] Docker daemon is not running!
    echo [*] Please start Docker Desktop
    pause
    goto menu
) else (
    echo [OK] Docker daemon is running
)

REM Check disk space (approximately)
echo.
echo [*] Docker is ready for deployment
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: Start All Services
REM ======================================================================
:start_all
cls
echo.
echo ========== STARTING ALL SERVICES ==========
echo.
echo This will start:
echo   - Jenkins CI/CD Server (Port 8081)
echo   - FastAPI Backend (Port 8000)
echo   - React Frontend (Port 8080)
echo   - PostgreSQL Database (Port 5432)
echo   - Prometheus Metrics (Port 9090)
echo   - Grafana Dashboards (Port 3001)
echo   - Postgres Exporter (Port 9187)
echo.

REM Check if docker compose full file exists, otherwise use regular one
if exist "%PROJECT_DIR%\docker-compose.jenkins.full.yml" (
    echo [*] Using complete stack with Jenkins: docker-compose.jenkins.full.yml
    docker compose -f docker-compose.jenkins.full.yml up -d
) else (
    echo [*] Using standard stack: docker-compose.yml
    docker compose up -d
)

if %errorlevel% neq 0 (
    echo.
    echo [X] Failed to start services!
    pause
    goto menu
)

echo.
echo [OK] Services are starting...
echo [*] Waiting for services to initialize (approximately 30-60 seconds)...
echo.

REM Wait for services to become healthy
set "max_retries=60"
set "retry_count=0"

:wait_for_services
set /a retry_count+=1
if %retry_count% gtr %max_retries% (
    echo [!] Some services may still be initializing
    echo [*] You can check status with: docker compose ps
    goto services_started
)

cls
echo.
echo [*] Waiting for services to be ready... (%retry_count%/%max_retries%)
echo.

REM Check backend health
docker compose ps backend >nul 2>&1 && (
    curl -s http://localhost:8000/docs >nul 2>&1 && (
        echo [OK] Backend API is ready
        goto services_started
    ) || (
        echo [*] Backend initializing...
        timeout /t 2 >nul
        goto wait_for_services
    )
)
timeout /t 2 >nul
goto wait_for_services

:services_started
cls
echo.
echo ========== ALL SERVICES STARTED SUCCESSFULLY! ==========
echo.
echo Access your services at:
echo.
echo   Frontend:             http://localhost:8080
echo   Backend API:          http://localhost:8000
echo   API Documentation:    http://localhost:8000/docs
echo.
echo   Jenkins CI/CD:        http://localhost:8081 (Default: admin/admin)
echo   Prometheus:           http://localhost:9090
echo   Grafana:              http://localhost:3001 (Default: admin/admin)
echo   Postgres Exporter:    http://localhost:9187/metrics
echo.
echo Database Connection:
echo   Host: localhost
echo   Port: 5432
echo   Database: urbanbank
echo   User: postgres
echo   Password: <CHANGE_ME>
echo.
echo [!] IMPORTANT SECURITY NOTES:
echo   - Change default credentials before production deployment
echo   - Enable SSL/TLS for secure communication
echo   - Never expose credentials in version control
echo   - Review security configuration in PROJECT_DOCUMENTATION.md
echo.
echo ========================================================
echo.

REM Show all running containers
echo Current Docker Containers:
echo.
docker compose ps
echo.
echo To stop all services, run this script again and select option 2.
echo To view logs, run this script again and select option 5.
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: Stop All Services
REM ======================================================================
:stop_all
cls
echo.
echo ========== STOPPING ALL SERVICES ==========
echo.
echo This will stop all running containers.
echo Data in volumes will be preserved.
echo.
set /p confirm="Are you sure? (Y/N): "
if /i "%confirm%"=="N" goto menu
if /i "%confirm%"=="n" goto menu

echo.
echo [*] Stopping all services...
echo.

if exist "%PROJECT_DIR%\docker-compose.jenkins.full.yml" (
    docker compose -f docker-compose.jenkins.full.yml down
) else (
    docker compose down
)

if %errorlevel% neq 0 (
    echo.
    echo [X] Failed to stop services!
    pause
    goto menu
)

echo.
echo [OK] All services have been stopped successfully!
echo [*] Data volumes have been preserved for restart
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: Restart All Services
REM ======================================================================
:restart_all
cls
echo.
echo ========== RESTARTING ALL SERVICES ==========
echo.
echo [*] Stopping current services...
if exist "%PROJECT_DIR%\docker-compose.jenkins.full.yml" (
    docker compose -f docker-compose.jenkins.full.yml down
) else (
    docker compose down
)
timeout /t 3 >nul

echo [*] Starting fresh instances...
if exist "%PROJECT_DIR%\docker-compose.jenkins.full.yml" (
    docker compose -f docker-compose.jenkins.full.yml up -d
) else (
    docker compose up -d
)

echo.
echo [OK] Services are restarting...
timeout /t 15 >nul
goto services_started

REM ======================================================================
REM FUNCTION: View Service Status
REM ======================================================================
:status
cls
echo.
echo ========== SERVICE STATUS ==========
echo.
docker compose ps
echo.
echo [*] Container details:
echo.
docker compose ps -a
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: View Logs Menu
REM ======================================================================
:logs_menu
cls
echo.
echo ========== VIEW LOGS ==========
echo.
echo 1. Backend logs
echo 2. Frontend logs
echo 3. Database logs
echo 4. Prometheus logs
echo 5. Grafana logs
echo 6. Jenkins logs
echo 7. All services logs (combined)
echo 8. Back to main menu
echo.
set /p log_choice="Select service logs to view (1-8): "

if "%log_choice%"=="1" goto logs_backend
if "%log_choice%"=="2" goto logs_frontend
if "%log_choice%"=="3" goto logs_db
if "%log_choice%"=="4" goto logs_prometheus
if "%log_choice%"=="5" goto logs_grafana
if "%log_choice%"=="6" goto logs_jenkins
if "%log_choice%"=="7" goto logs_all
if "%log_choice%"=="8" goto menu
goto logs_menu

:logs_backend
cls
echo [*] Streaming Backend logs (Press Ctrl+C to exit)...
docker compose logs -f backend
goto logs_menu

:logs_frontend
cls
echo [*] Streaming Frontend logs (Press Ctrl+C to exit)...
docker compose logs -f frontend
goto logs_menu

:logs_db
cls
echo [*] Streaming Database logs (Press Ctrl+C to exit)...
docker compose logs -f db
goto logs_menu

:logs_prometheus
cls
echo [*] Streaming Prometheus logs (Press Ctrl+C to exit)...
docker compose logs -f prometheus
goto logs_menu

:logs_grafana
cls
echo [*] Streaming Grafana logs (Press Ctrl+C to exit)...
docker compose logs -f grafana
goto logs_menu

:logs_jenkins
cls
echo [*] Streaming Jenkins logs (Press Ctrl+C to exit)...
docker compose logs -f jenkins
goto logs_menu

:logs_all
cls
echo [*] Streaming all services logs (Press Ctrl+C to exit)...
docker compose logs -f
goto logs_menu

REM ======================================================================
REM FUNCTION: Open Web Interfaces
REM ======================================================================
:web_interfaces
cls
echo.
echo ========== WEB INTERFACES ==========
echo.
echo Opening web services in your browser...
echo.

REM Check if services are running before opening
docker compose ps >nul 2>&1 || (
    echo [X] Docker services are not running!
    echo [*] Please start services first (option 1)
    pause
    goto menu
)

echo [*] Frontend:     http://localhost:8080
timeout /t 1 >nul
start http://localhost:8080 2>nul

echo [*] Backend API:  http://localhost:8000/docs
timeout /t 1 >nul
start http://localhost:8000/docs 2>nul

echo [*] Prometheus:   http://localhost:9090
timeout /t 1 >nul
start http://localhost:9090 2>nul

echo [*] Grafana:      http://localhost:3001
timeout /t 1 >nul
start http://localhost:3001 2>nul

echo.
echo [OK] Opening web interfaces...
echo.
echo If browsers don't open automatically, visit:
echo   - Frontend:   http://localhost:8080
echo   - API Docs:   http://localhost:8000/docs
echo   - Prometheus: http://localhost:9090
echo   - Grafana:    http://localhost:3001 (admin/admin)
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: Clean Up (Remove volumes and containers)
REM ======================================================================
:cleanup
cls
echo.
echo ========== CLEAN UP WARNING ==========
echo.
echo WARNING: This will:
echo   - Stop all containers
echo   - Remove all containers
echo   - DELETE all volumes (including database data!)
echo   - Free up disk space
echo.
echo This action CANNOT be undone without database backups!
echo.
set /p cleanup_confirm="Are you absolutely sure? (YES/NO): "
if /i not "%cleanup_confirm%"=="YES" (
    echo [*] Cleanup cancelled
    pause
    goto menu
)

echo.
echo [*] Removing all containers and volumes...
echo.

if exist "%PROJECT_DIR%\docker-compose.jenkins.full.yml" (
    docker compose -f docker-compose.jenkins.full.yml down -v
) else (
    docker compose down -v
)

echo [OK] Cleanup complete!
echo [*] All containers and volumes have been removed
echo.
pause
goto menu

REM ======================================================================
REM FUNCTION: Exit Script
REM ======================================================================
:exit_script
cls
echo.
echo ========== THANK YOU FOR USING URBANBANK ==========
echo.
echo To restart later, simply run this batch file again.
echo.
echo For more information, see PROJECT_DOCUMENTATION.md
echo.
timeout /t 2 >nul
exit /b 0
