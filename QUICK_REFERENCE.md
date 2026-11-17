# 📌 UrbanBank DevOps - Quick Reference Card

## 🚀 Quick Start (Copy & Paste)

```bash
# 1. Navigate to project
cd C:\path\to\UrbanBank_ServerCrashs-Devops_Solution-main

# 2. Run launcher
urbanbank-start.bat

# 3. Select Option 1 (START All Services)

# 4. Wait 1-2 minutes...

# 5. Access services at URLs below
```

---

## 🌐 Service URLs

| Service | URL | Login |
|---------|-----|-------|
| Frontend | http://localhost:8080 | - |
| API Docs | http://localhost:8000/docs | - |
| Prometheus | http://localhost:9090 | - |
| Grafana | http://localhost:3001 | admin/admin |
| Jenkins | http://localhost:8080 | See config |
| Database | localhost:5432 | postgres/postgres |

---

## 📋 Batch File Menu Options

```
1. START All Services      → Run everything
2. STOP All Services       → Clean shutdown
3. RESTART All Services    → Fresh start
4. View Service Status     → Monitor containers
5. View Service Logs       → Debug issues
6. Open Web Interfaces     → Launch browsers
7. Check Prerequisites     → Verify setup
8. Clean Up                → Delete all (⚠️)
9. EXIT                    → Close menu
```

---

## 📖 Documentation Guide

```
START HERE:
  GET_STARTED.md (5 min) ← Quick overview
  
THEN READ:
  QUICK_START.md (30 min) ← Detailed guide
  README_COMPLETE_SETUP.md (20 min) ← Full overview
  JENKINS_SETUP.md (25 min) ← CI/CD setup
  
REFERENCE:
  INDEX.md (5 min) ← Navigation
  PROJECT_DOCUMENTATION.md (1 hour) ← Deep dive
```

---

## 🐛 Common Issues

| Issue | Solution |
|-------|----------|
| Docker not running | Start Docker Desktop |
| Port in use | netstat -ano &#124; findstr :8080 |
| Services won't start | Run Option 7 (Check Prerequisites) |
| Database error | Run Option 3 (RESTART) |
| High CPU/Memory | Run Option 2 (STOP) |
| Logs needed | Run Option 5 (View Logs) |

---

## 🔄 Daily Workflow

```
Morning:
  urbanbank-start.bat → Option 1

During Day:
  Edit files → Auto reload
  Option 5 → Check logs

Evening:
  urbanbank-start.bat → Option 2
```

---

## 🔧 System Requirements

- Windows 10/11 (64-bit)
- 8GB RAM (16GB recommended)
- 10GB free disk space
- Docker Desktop 4.0+

---

## 📊 Service Status

```
Run: urbanbank-start.bat → Option 4
Shows:
  ✓ Running containers
  ✓ Port mappings
  ✓ CPU/Memory usage
  ✓ Service health
```

---

## 🧪 Testing the Setup

```
1. Frontend:
   Open http://localhost:8080
   Should see dashboard

2. Backend:
   Open http://localhost:8000/docs
   Should see API documentation

3. Grafana:
   Open http://localhost:3001
   Login: admin/admin
   Should see dashboards

4. Prometheus:
   Open http://localhost:9090
   Should see metrics
```

---

## 🔐 Important Passwords

```
Grafana:     admin / admin    ⚠️ CHANGE THIS!
Database:    postgres / postgres ⚠️ CHANGE THIS!
Jenkins:     See docker-compose.jenkins.full.yml
```

---

## 📞 Help Commands

```
Logs:
  urbanbank-start.bat → Option 5

Status:
  urbanbank-start.bat → Option 4

Prerequisites:
  urbanbank-start.bat → Option 7

Documentation:
  READ: GET_STARTED.md (then QUICK_START.md)
```

---

## 🎯 What Was Delivered

✅ Full-stack application (Backend + Frontend)  
✅ Complete Docker setup (7 services)  
✅ Monitoring (Prometheus + Grafana)  
✅ CI/CD pipeline (Jenkins with 11 stages)  
✅ Single-click launcher (urbanbank-start.bat)  
✅ Complete documentation (7 files, 70+ pages)  
✅ Zero manual Docker commands needed  

---

## 🚀 Next Actions

1. Read GET_STARTED.md (5 min)
2. Run urbanbank-start.bat → Option 1
3. Access http://localhost:8080
4. Explore dashboards
5. Read QUICK_START.md for details

---

## 📧 Need Help?

1. Check QUICK_START.md → Troubleshooting
2. View logs: Option 5 in batch file
3. Check prerequisites: Option 7
4. Read PROJECT_DOCUMENTATION.md

---

**Version**: 1.0 | **Status**: Production Ready | **Date**: April 2026

**Keep this card handy for quick reference!** 📌
