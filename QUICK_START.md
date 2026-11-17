# UrbanBank Quick Start Guide

## 🚀 Getting Started with urbanbank-start.bat

### Prerequisites
- ✅ **Windows 10/11** (64-bit)
- ✅ **Docker Desktop** installed and running
- ✅ **Administrator access** (for Docker operations)
- ✅ At least **8GB RAM** (16GB recommended)
- ✅ At least **10GB free disk space**

### Installation Steps

#### 1. Install Docker Desktop
1. Download from: https://www.docker.com/products/docker-desktop
2. Install with default settings
3. Restart your computer
4. Verify installation:
   ```bash
   docker --version
   docker compose version
   ```

#### 2. Clone/Download Project
```bash
# Navigate to your projects directory
cd C:\Projects

# Clone the repository (if using Git)
git clone <repository-url>
cd UrbanBank_ServerCrashs-Devops_Solution-main
```

#### 3. Run the Batch File
```bash
# Option 1: Double-click the file
# In File Explorer, navigate to the project root and double-click: urbanbank-start.bat

# Option 2: Run from Command Prompt
cd C:\path\to\project
urbanbank-start.bat

# Option 3: Run from PowerShell
cd C:\path\to\project
.\urbanbank-start.bat
```

---

## 📋 Menu Options Explained

### 1. START All Services
- Starts all Docker containers
- Waits for services to be ready
- Displays access URLs
- **First time setup**: Takes 1-2 minutes
- **Subsequent runs**: Takes 30-60 seconds

**What starts:**
- PostgreSQL Database
- Backend API (FastAPI)
- Frontend (React + Vite)
- Prometheus (Metrics)
- Grafana (Dashboards)
- Postgres Exporter (DB monitoring)
- Jenkins (CI/CD)

### 2. STOP All Services
- Gracefully stops all containers
- Preserves all data in Docker volumes
- Frees system resources
- Safe to run anytime

### 3. RESTART All Services
- Stops all services
- Removes containers
- Starts fresh instances
- Useful for clearing memory/cache

### 4. View Service Status
- Shows all running containers
- Shows CPU/Memory usage
- Shows port mappings
- Shows container status

### 5. View Service Logs
- Options to view logs from specific services
- Real-time streaming (Ctrl+C to exit)
- Useful for debugging issues
- Colors for better readability

**Available services:**
- Backend logs
- Frontend logs
- Database logs
- Prometheus logs
- Grafana logs
- Jenkins logs
- All services combined

### 6. Open Web Interfaces
- Opens all web services in your default browser
- Automatically navigates to:
  - Frontend: http://localhost:8080
  - Backend Docs: http://localhost:8000/docs
  - Prometheus: http://localhost:9090
  - Grafana: http://localhost:3001

### 7. Check Prerequisites
- Verifies Docker installation
- Checks Docker Compose
- Tests Docker daemon
- Confirms system readiness

### 8. Clean Up
- ⚠️ **WARNING**: Destructive operation
- Removes ALL containers
- Deletes ALL volumes (including database data!)
- Frees all disk space
- **Cannot be undone** without backups

### 9. EXIT
- Closes the batch file
- Services continue running if started

---

## 🔗 Service URLs & Access

### Frontend Application
```
URL: http://localhost:8080
Purpose: React dashboard for branch monitoring
Features: Live metrics, alerts, incident tracking
```

### Backend API
```
URL: http://localhost:8000
Swagger Docs: http://localhost:8000/docs
Purpose: FastAPI REST endpoints
Methods: GET, POST, PUT, DELETE
Authentication: None (default), add as needed
```

### Jenkins CI/CD
```
URL: http://localhost:8080
Default User: admin
Default Password: <CHANGE_ME>
Purpose: Automated build, test, deploy pipeline
Features: Code checkout, testing, Docker build, deployment
Pipeline File: Jenkinsfile (in project root)
```

### Prometheus
```
URL: http://localhost:9090
Purpose: Time-series metrics database
Features: Metrics query, graphs, alerts configuration
Data Retention: 30 days (configurable)
Scrape Interval: 15 seconds
```

### Grafana
```
URL: http://localhost:3001
Default User: admin
Default Password: <CHANGE_ME>
Purpose: Visualization dashboard
Features: Real-time graphs, alerts, multiple data sources
Note: Change password after first login!
```

### Database
```
Host: localhost
Port: 5432
Database: urbanbank
User: postgres
Password: <CHANGE_ME>
Type: PostgreSQL 16
GUI Tools: DBeaver, pgAdmin (optional)
```

### Postgres Exporter
```
URL: http://localhost:9187/metrics
Purpose: Export database metrics to Prometheus
Metrics: Connections, queries, performance stats
Updated every 15 seconds
```

---

## 📊 Service Dependency Graph

```
User
  ↓
Frontend (React) :8080
  ↓
Backend API (FastAPI) :8000
  ↓
PostgreSQL Database :5432
  ↑
Prometheus :9090 (scrapes metrics)
  ↑
Grafana :3001 (visualizes Prometheus data)
  ↑
Jenkins :8080 (manages CI/CD pipeline)
```

---

## 🐛 Troubleshooting

### Issue: "Docker is not running"
**Solution:**
```bash
# Start Docker Desktop
# Windows: Press Windows key, type "Docker Desktop", press Enter
# Wait 30 seconds for Docker to fully initialize
# Try the batch file again
```

### Issue: "Port is already in use"
**Solution:**
```bash
# Find process using the port
netstat -ano | findstr :8080

# Kill the process (replace PID with actual number)
taskkill /PID <PID> /F

# Or: Restart Docker Desktop
```

### Issue: "Services not starting / stuck in 'Creating' state"
**Solution:**
```bash
# Option 1: Restart Docker
docker compose down -v
# Wait 10 seconds
docker compose up -d

# Option 2: Restart Docker Desktop
# Click Docker icon in taskbar → Quit Docker Desktop
# Wait 10 seconds, restart Docker Desktop
```

### Issue: "Cannot connect to database"
**Solution:**
```bash
# Check database container
docker compose ps db

# Check database logs
docker compose logs db

# If stuck, remove and restart
docker compose down -v
docker compose up -d db
# Wait 30 seconds before starting other services
```

### Issue: "Frontend shows blank page"
**Solution:**
```bash
# Clear browser cache
# Ctrl+Shift+Delete → Clear browsing data → Select "All time"

# Or: Rebuild frontend
docker compose down
docker compose build frontend
docker compose up -d

# Check frontend logs
docker compose logs -f frontend
```

### Issue: "Jenkins won't start"
**Solution:**
```bash
# Check Jenkins logs
docker compose logs jenkins

# Jenkins takes longer to start (1-2 minutes)
# Wait longer before trying to access

# Reset Jenkins
docker compose down
docker volume remove <jenkins_volume_name>
docker compose up -d jenkins
```

### Issue: "High CPU/Memory usage"
**Solution:**
```bash
# Check resource usage
docker stats

# Reduce services if needed
# Stop less critical services:
docker compose stop prometheus grafana

# Or: Increase Docker resources
# Docker Desktop → Settings → Resources → Memory (increase to 12-16GB)
```

---

## 🔐 Security Notes

### Default Credentials
```
Grafana:  admin / admin (CHANGE THIS!)
Jenkins:  Configured in docker-compose
Database: postgres / postgres (CHANGE THIS!)
```

### Before Production
- [ ] Change all default passwords
- [ ] Enable SSL/TLS certificates
- [ ] Configure firewall rules
- [ ] Set up backup procedures
- [ ] Review security policies in PROJECT_DOCUMENTATION.md
- [ ] Enable authentication on all APIs
- [ ] Rotate access keys regularly
- [ ] Update all images to latest versions

---

## 📈 Performance Optimization

### For Development (Current Settings)
- Database: 5432 (local connection)
- Memory limit: 2GB per service (configurable)
- CPU shares: Equal distribution

### For Production (Recommendations)
```yaml
# Increase resource limits
memory: 4GB
cpus: 2

# Enable read replicas for database
# Add caching layer (Redis)
# Enable connection pooling
# Configure auto-scaling
# Enable monitoring and alerting
```

---

## 🧹 Cleanup & Maintenance

### Daily Maintenance
```bash
# View logs for issues
option 5 (View Logs) → option 7 (All services)

# Check service status
option 4 (View Status)

# Restart if needed
option 3 (Restart All)
```

### Weekly Maintenance
```bash
# Clean up Docker
docker system prune

# Check disk usage
docker system df

# Review database size
docker compose exec db psql -U postgres -d urbanbank -c "\l+"
```

### Monthly Tasks
```bash
# Backup database
docker compose exec db pg_dump -U postgres urbanbank > backup.sql

# Update Docker images
docker compose pull

# Review logs for errors
docker compose logs | grep -i error
```

---

## 📚 Project Structure

```
UrbanBank_ServerCrashs-Devops_Solution-main/
├── Backend/
│   ├── main.py                 # FastAPI entry point
│   ├── crud.py                 # Database operations
│   ├── models.py               # SQLAlchemy models
│   ├── database.py             # Database configuration
│   ├── requirements.txt         # Python dependencies
│   ├── Dockerfile              # Docker image
│   └── routers/                # API endpoints
│
├── Frontend/
│   ├── src/                    # React components
│   ├── package.json            # NPM dependencies
│   ├── vite.config.ts          # Vite configuration
│   ├── Dockerfile              # Docker image
│   └── public/                 # Static assets
│
├── k8s/                        # Kubernetes manifests
├── ansible/                    # Ansible playbooks
├── prometheus/                 # Prometheus config
├── grafana/                    # Grafana dashboards
├── docker-compose.yml          # Multi-container setup
├── docker-compose.jenkins.full.yml  # With Jenkins
├── Jenkinsfile                 # CI/CD pipeline
├── urbanbank-start.bat         # ← THIS FILE
├── PROJECT_DOCUMENTATION.md    # Full documentation
└── README.md                   # Project overview
```

---

## 🚀 Next Steps

### After First Launch
1. ✅ Access all services at their URLs
2. ✅ Change default passwords
3. ✅ Explore the dashboards
4. ✅ Review logs for issues
5. ✅ Configure Grafana dashboards

### Development
1. Edit Backend code → automatic reload
2. Edit Frontend code → hot refresh
3. Monitor changes in logs
4. Test via API endpoints
5. Check Prometheus metrics

### Deployment
1. Review PROJECT_DOCUMENTATION.md
2. Configure Jenkins pipeline
3. Set up SonarQube integration
4. Enable Kubernetes deployment
5. Configure CI/CD triggers

---

## 📞 Support & Resources

### Documentation
- `PROJECT_DOCUMENTATION.md` - Complete project documentation
- Swagger API Docs: http://localhost:8000/docs
- Grafana Dashboards: http://localhost:3001

### External Resources
- [Docker Documentation](https://docs.docker.com)
- [FastAPI](https://fastapi.tiangolo.com)
- [React Documentation](https://react.dev)
- [PostgreSQL](https://www.postgresql.org)
- [Prometheus](https://prometheus.io)
- [Grafana](https://grafana.com)
- [Jenkins](https://www.jenkins.io)

### Common Commands
```bash
# View all services
docker compose ps

# View specific service logs
docker compose logs backend
docker compose logs frontend
docker compose logs db

# Execute commands in container
docker compose exec db psql -U postgres -d urbanbank

# Access container shell
docker compose exec backend /bin/bash
docker compose exec frontend /bin/sh

# Rebuild specific service
docker compose build backend
docker compose up -d backend

# View resource usage
docker stats

# Clean up everything
docker compose down -v
```

---

## 📝 Notes

- All data is stored in Docker volumes (persistent)
- Removing volumes will delete all data
- Services take 1-2 minutes to fully initialize
- Some services have startup delays (Jenkins takes longest)
- URLs may show "Connection refused" if services aren't ready yet
- Check logs if services don't start properly

---

**Version**: 1.0  
**Last Updated**: April 2026  
**Status**: Production Ready
