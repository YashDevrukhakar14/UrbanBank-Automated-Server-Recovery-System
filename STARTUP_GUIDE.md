# UrbanBank Project - Complete Startup Guide

## ✅ Pre-Startup Checklist

Before running the project, ensure:
- [ ] Docker Desktop is installed and running
- [ ] Docker Compose v2.0+ is installed
- [ ] Ports 8000, 8080, 8081, 9090, 3001, 5432, 9187, 50000 are available
- [ ] At least 8GB free disk space (for Docker images and volumes)
- [ ] Administrator privileges (if on Windows)

## 🚀 Quick Start (Recommended)

### Method 1: Using the Batch File (Windows - Easiest)

1. **Open Command Prompt or PowerShell** in the project root directory
2. **Run the batch file:**
   ```bash
   urbanbank-start.bat
   ```
3. **Select Option 1** from the menu: "START All Services (Complete Setup)"
4. **Wait 30-60 seconds** for services to initialize
5. **Access the services** (see URLs below)

### Method 2: Using Docker Compose Command Line

```bash
# Start all services with Jenkins
docker compose -f docker-compose.jenkins.full.yml up -d

# Or without Jenkins
docker compose up -d

# Wait for services to initialize
docker compose ps

# Check logs
docker compose logs -f
```

## 📍 Service URLs & Credentials

After startup, access services at:

| Service | URL | Username | Password | Notes |
|---------|-----|----------|----------|-------|
| **Frontend** | http://localhost:8080 | - | - | React UI |
| **Backend API** | http://localhost:8000 | - | - | FastAPI |
| **API Docs** | http://localhost:8000/docs | - | - | Swagger UI |
| **Jenkins CI/CD** | http://localhost:8081 | admin | admin | **Port: 8081** (NOT 8080!) |
| **Prometheus** | http://localhost:9090 | - | - | Metrics |
| **Grafana** | http://localhost:3001 | admin | admin | Dashboards |
| **Postgres Exporter** | http://localhost:9187/metrics | - | - | DB Metrics |

## 🗄️ Database Connection

```
Host: localhost
Port: 5432
Database: urbanbank
Username: postgres
Password: <CHANGE_ME>
```

## ⚠️ Port Allocation (Fixed)

**CRITICAL: Jenkins now uses port 8081 to avoid collision with Frontend**

```
Port 8000  -> Backend (FastAPI)
Port 5432  -> PostgreSQL Database
Port 8080  -> Frontend (React)
Port 8081  -> Jenkins (CHANGED FROM 8080)
Port 9090  -> Prometheus
Port 3001  -> Grafana
Port 9187  -> Postgres Exporter
Port 50000 -> Jenkins Agent Port
```

## 🔧 Common Commands

### Check Service Status
```bash
# Using batch file - Select Option 4
urbanbank-start.bat

# Using Docker command
docker compose ps
```

### View Service Logs
```bash
# Using batch file - Select Option 5
urbanbank-start.bat

# Specific service
docker compose logs -f backend
docker compose logs -f jenkins
docker compose logs -f frontend
```

### Stop All Services
```bash
# Using batch file - Select Option 2
urbanbank-start.bat

# Using Docker command
docker compose down
```

### Restart Services
```bash
# Using batch file - Select Option 3
urbanbank-start.bat

# Using Docker command
docker compose restart
```

### Full Clean Up (Remove volumes)
```bash
# Using batch file - Select Option 8
urbanbank-start.bat

# Using Docker command
docker compose down -v
```

## 🧪 Jenkins Pipeline Setup

### First-Time Jenkins Setup

1. **Access Jenkins at http://localhost:8081**
2. **Unlock Jenkins:**
   - Get unlock code from logs:
     ```bash
     docker compose logs jenkins | grep -i "unlock"
     ```
   - Or check Jenkins logs in docker desktop
3. **Install Suggested Plugins**
4. **Create Admin User** (if prompted)

### Install Required Plugins

Navigate to **Manage Jenkins → Manage Plugins → Available**

Search for and install:
- Pipeline
- Docker Pipeline
- Docker
- Git
- Green Balls
- AnsiColor

### Create/Run Pipeline

1. Go to **New Item**
2. Select **Pipeline**
3. **Configure:**
   - **Pipeline script from SCM** → Git
   - **Repository URL:** (your repo)
   - **Script Path:** Jenkinsfile
4. **Save & Build**

## 🐛 Troubleshooting

### Issue: Port Already in Use

```bash
# Find process using port (Windows)
netstat -ano | findstr :8080
netstat -ano | findstr :8081

# Kill process (Windows)
taskkill /PID <PID> /F

# Or change Docker port mapping
```

### Issue: Services Not Starting

```bash
# Check Docker is running
docker ps

# View detailed logs
docker compose logs -f

# Rebuild images
docker compose build --no-cache
docker compose up -d
```

### Issue: Database Connection Error

```bash
# Verify DB is running
docker compose ps db

# Check DB logs
docker compose logs db

# Restart database
docker compose restart db
```

### Issue: Frontend Blank Page

```bash
# Check backend is running
curl http://localhost:8000/docs

# Check frontend logs
docker compose logs frontend
```

### Issue: Jenkins Won't Start

```bash
# Check Jenkins logs
docker compose logs jenkins

# Increase memory (edit docker-compose file)
JAVA_OPTS: -Xmx2048m -Xms512m
```

## 📊 Performance Monitoring

- **Prometheus:** http://localhost:9090 - Query metrics
- **Grafana:** http://localhost:3001 - Visualize dashboards
- **Postgres Exporter:** http://localhost:9187/metrics - Database metrics

## 🔐 Security Notes

**IMPORTANT - Before Production:**
- [ ] Change all default passwords
- [ ] Disable debug mode
- [ ] Enable SSL/TLS
- [ ] Configure firewall rules
- [ ] Review secrets in .env files
- [ ] Never commit credentials to git

## 📝 Getting Help

Check these files for more information:
- `PROJECT_DOCUMENTATION.md` - Full project details
- `JENKINS_SETUP.md` - Jenkins configuration guide
- `docker-compose.jenkins.full.yml` - Full service config
- `Jenkinsfile` - CI/CD pipeline definition

---

**Created:** 2026-05-05  
**Port Collision Fix:** Jenkins moved from 8080 to 8081  
**Last Updated:** After port collision resolution
