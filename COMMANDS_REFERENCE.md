# 🛠️ UrbanBank Project - Command Reference Guide

**Last Updated:** 2026-05-05  
**Status:** Ready for use

---

## 🎯 Quick Access URLs

```
Frontend:           http://localhost:8080
Backend API:        http://localhost:8000
Backend Docs:       http://localhost:8000/docs
Jenkins:            http://localhost:8081/jenkins
Prometheus:         http://localhost:9090
Grafana:            http://localhost:3001
DB Exporter:        http://localhost:9187/metrics
```

---

## 🚀 Starting & Stopping Services

### Start All Services (Using Batch File - Windows)
```bash
urbanbank-start.bat
# Then select Option 1: "START All Services"
```

### Start All Services (Using Docker Compose)
```bash
cd <project-root>
docker compose -f docker-compose.jenkins.full.yml up -d
```

### Stop All Services
```bash
# Using batch file: Select Option 2
urbanbank-start.bat

# Using Docker Compose
docker compose -f docker-compose.jenkins.full.yml down
```

### Restart All Services
```bash
# Using batch file: Select Option 3
urbanbank-start.bat

# Using Docker Compose
docker compose -f docker-compose.jenkins.full.yml restart
```

### Restart Specific Service
```bash
# Backend
docker compose -f docker-compose.jenkins.full.yml restart backend

# Frontend
docker compose -f docker-compose.jenkins.full.yml restart frontend

# Jenkins
docker compose -f docker-compose.jenkins.full.yml restart jenkins

# Database
docker compose -f docker-compose.jenkins.full.yml restart db
```

---

## 📊 Monitoring Commands

### Check Service Status
```bash
# Using batch file: Select Option 4
urbanbank-start.bat

# Using Docker Compose
docker compose -f docker-compose.jenkins.full.yml ps
docker compose -f docker-compose.jenkins.full.yml ps --no-trunc
```

### View Service Logs

#### All Services
```bash
# Using batch file: Select Option 5 (then choose service)
urbanbank-start.bat

# Using Docker Compose - Follow all logs
docker compose -f docker-compose.jenkins.full.yml logs -f

# View last 50 lines
docker compose -f docker-compose.jenkins.full.yml logs --tail 50
```

#### Specific Service Logs
```bash
# Backend logs
docker compose -f docker-compose.jenkins.full.yml logs -f backend

# Frontend logs
docker compose -f docker-compose.jenkins.full.yml logs -f frontend

# Jenkins logs
docker compose -f docker-compose.jenkins.full.yml logs -f jenkins

# Database logs
docker compose -f docker-compose.jenkins.full.yml logs -f db

# Prometheus logs
docker compose -f docker-compose.jenkins.full.yml logs -f prometheus

# Grafana logs
docker compose -f docker-compose.jenkins.full.yml logs -f grafana
```

#### Stream Logs in Real-Time
```bash
docker compose -f docker-compose.jenkins.full.yml logs -f --tail 20
```

---

## 🔧 Container Management

### List All Containers
```bash
docker ps
docker ps -a
```

### View Container Details
```bash
# Show container info
docker inspect urbanbank-jenkins
docker inspect urbanbank-backend
docker inspect urbanbank-frontend
docker inspect urbanbank-db
```

### Enter Container Shell
```bash
# Backend shell
docker compose -f docker-compose.jenkins.full.yml exec backend bash

# Frontend shell
docker compose -f docker-compose.jenkins.full.yml exec frontend sh

# Database shell (psql)
docker compose -f docker-compose.jenkins.full.yml exec db psql -U postgres -d urbanbank

# Jenkins shell
docker compose -f docker-compose.jenkins.full.yml exec jenkins bash
```

### View Container Resource Usage
```bash
docker stats
docker stats urbanbank-backend
docker stats urbanbank-jenkins
```

---

## 💾 Database Management

### Connect to Database (From Host)
```bash
# Using psql directly
psql -h localhost -p 5432 -U postgres -d urbanbank

# Using Docker exec
docker compose -f docker-compose.jenkins.full.yml exec db psql -U postgres -d urbanbank
```

### Database Credentials
```
Host: localhost
Port: 5432
Database: urbanbank
Username: postgres
Password: <CHANGE_ME>
```

### Common Database Commands
```sql
-- List all databases
\l

-- List all tables
\dt

-- Describe a table
\d metrics
\d alerts
\d incidents
\d branches

-- Query data
SELECT * FROM branches;
SELECT * FROM metrics ORDER BY recorded_at DESC LIMIT 10;
SELECT * FROM alerts ORDER BY fired_at DESC LIMIT 10;
SELECT * FROM incidents ORDER BY started_at DESC LIMIT 10;

-- Check database size
SELECT pg_database.datname, pg_size_pretty(pg_database.size(pg_database.datname))
FROM pg_database ORDER BY pg_database.size DESC;
```

---

## 🧹 Cleanup Operations

### Clean Up Stopped Containers & Unused Images
```bash
docker system prune -f
docker system prune -a -f
```

### Remove All Volumes (Clean Slate)
```bash
# Using batch file: Select Option 8
urbanbank-start.bat

# Using Docker Compose
docker compose -f docker-compose.jenkins.full.yml down -v
```

### Remove Specific Volume
```bash
docker volume rm urbanbank_pgdata
docker volume rm jenkins_home
docker volume rm prometheus_data
docker volume rm grafana_data
```

### Remove All Data (Full Reset)
```bash
docker compose -f docker-compose.jenkins.full.yml down -v
docker volume prune -f
docker system prune -a -f
```

---

## 🔍 Troubleshooting Commands

### Check Port Usage
```bash
# Windows - Check specific port
netstat -ano | findstr :8080
netstat -ano | findstr :8081
netstat -ano | findstr :8000
netstat -ano | findstr :5432
netstat -ano | findstr :9090
netstat -ano | findstr :3001

# Kill process using port (Windows)
taskkill /PID <PID> /F
```

### Verify Service Health
```bash
# Check if backend is running
curl http://localhost:8000/health

# Check if frontend is running
curl http://localhost:8080

# Check if Jenkins is running
curl -s http://localhost:8081/jenkins | findstr "Jenkins"

# Check if Prometheus is running
curl http://localhost:9090/-/healthy

# Check if Grafana is running
curl http://localhost:3001/api/health
```

### Rebuild Images
```bash
# Rebuild all images
docker compose -f docker-compose.jenkins.full.yml build --no-cache

# Rebuild specific image
docker compose -f docker-compose.jenkins.full.yml build --no-cache backend
docker compose -f docker-compose.jenkins.full.yml build --no-cache frontend
```

### Check Docker Daemon Status
```bash
docker ps
docker info
```

---

## 🐛 Common Issues & Solutions

### Issue: "Port 8080 already in use"
```bash
# Find process using port 8080
netstat -ano | findstr :8080

# Kill the process
taskkill /PID <PID> /F

# Or change port in docker-compose.yml
# Change: "8080:80" to "8090:80" for frontend
```

### Issue: "Cannot connect to Docker daemon"
```bash
# Check if Docker Desktop is running
# Restart Docker Desktop
# Or restart Docker service:
docker daemon restart
```

### Issue: "Permission denied" errors
```bash
# Run as Administrator
# Or check file permissions
```

### Issue: "Services not starting"
```bash
# Check logs
docker compose -f docker-compose.jenkins.full.yml logs

# Rebuild images
docker compose -f docker-compose.jenkins.full.yml build --no-cache

# Start fresh
docker compose -f docker-compose.jenkins.full.yml down -v
docker compose -f docker-compose.jenkins.full.yml up -d
```

### Issue: "Backend cannot connect to database"
```bash
# Verify database is running
docker compose -f docker-compose.jenkins.full.yml ps db

# Check database logs
docker compose -f docker-compose.jenkins.full.yml logs db

# Restart database
docker compose -f docker-compose.jenkins.full.yml restart db

# Restart backend
docker compose -f docker-compose.jenkins.full.yml restart backend
```

---

## 📈 Performance & Optimization

### View Resource Usage
```bash
# Real-time container stats
docker stats

# Specific container
docker stats urbanbank-backend
```

### Optimize Docker
```bash
# Prune unused resources
docker system prune -f

# Remove dangling images
docker image prune -f

# Remove dangling volumes
docker volume prune -f
```

### Increase Memory for Services
Edit `docker-compose.jenkins.full.yml` and add:
```yaml
services:
  jenkins:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G
```

---

## 📝 Useful File Locations

```
Project Root:
  <project-root>

Backend:
  Backend/main.py                 - Main FastAPI application
  Backend/requirements.txt        - Python dependencies
  Backend/Dockerfile             - Backend container definition

Frontend:
  Frontend/src/App.tsx           - React main component
  Frontend/package.json          - NPM dependencies
  Frontend/Dockerfile            - Frontend container definition

Docker Compose:
  docker-compose.yml             - Standard stack
  docker-compose.jenkins.full.yml - With Jenkins
  docker-compose.jenkins.yml     - Jenkins only

Configuration:
  prometheus/prometheus.yml      - Prometheus config
  grafana/provisioning/          - Grafana dashboards
  ansible/                       - Infrastructure automation

Starter Script:
  urbanbank-start.bat            - Windows batch file for starting services
```

---

## 🎓 Testing the Stack

### Test Frontend
```bash
curl http://localhost:8080
# Or open in browser: http://localhost:8080
```

### Test Backend
```bash
# Health check
curl http://localhost:8000/health

# Swagger UI
curl http://localhost:8000/docs
# Or open in browser: http://localhost:8000/docs

# Example API call
curl http://localhost:8000/api/branches
```

### Test Database Connection
```bash
docker compose -f docker-compose.jenkins.full.yml exec db \
  psql -U postgres -d urbanbank -c "SELECT 1"
```

### Test Metrics
```bash
# Prometheus
curl http://localhost:9090/api/v1/query?query=up

# Prometheus targets
curl http://localhost:9090/api/v1/targets
```

---

## 🚀 Advanced Operations

### View Docker Network
```bash
docker network ls
docker network inspect urbanbank_servercrashs-devops_solution-main_urbanban
```

### Execute Commands in Container
```bash
# Run a Python script in backend
docker compose -f docker-compose.jenkins.full.yml exec backend python script.py

# Run npm command in frontend
docker compose -f docker-compose.jenkins.full.yml exec frontend npm run build

# Run database backup
docker compose -f docker-compose.jenkins.full.yml exec db \
  pg_dump -U postgres urbanbank > backup.sql
```

### Copy Files Between Host and Container
```bash
# Copy from host to container
docker cp localfile.txt urbanbank-backend:/app/

# Copy from container to host
docker cp urbanbank-backend:/app/file.txt ./localfile.txt
```

---

## 📞 Support & Documentation

For more information, see:
- **STARTUP_GUIDE.md** - Complete startup guide
- **DEPLOYMENT_SUCCESS.md** - Deployment status report
- **VERIFICATION_REPORT.md** - Verification details
- **PROJECT_DOCUMENTATION.md** - Full project docs
- **JENKINS_SETUP.md** - Jenkins configuration
- **README_COMPLETE_SETUP.md** - Complete setup guide
- **QUICK_REFERENCE.md** - Quick reference

---

## 🎯 Quick Checklist

- [ ] Docker Desktop installed and running
- [ ] Run `urbanbank-start.bat` or `docker compose -f docker-compose.jenkins.full.yml up -d`
- [ ] Wait 1-2 minutes for services to initialize
- [ ] Access frontend at http://localhost:8080
- [ ] Access backend docs at http://localhost:8000/docs
- [ ] Access Jenkins at http://localhost:8081/jenkins
- [ ] Access Prometheus at http://localhost:9090
- [ ] Access Grafana at http://localhost:3001
- [ ] Verify all containers with `docker compose ps`
- [ ] Check logs with `docker compose logs -f`

---

**Created:** 2026-05-05  
**Status:** Ready for production use  
**Version:** 1.0  
**Port Collision Fix:** ✅ Applied to Jenkins (8081)
