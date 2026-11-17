# Jenkins CI/CD Pipeline Documentation

## 🔧 Enhanced Jenkinsfile Overview

### What's New in This Version

The enhanced Jenkinsfile implements a **complete DevOps workflow** with the following improvements:

#### ✨ New Features
- **Cleaner stage organization** with emoji indicators
- **Better error handling** and exit conditions
- **Parameter-driven execution** (optional tests/builds)
- **Comprehensive reporting** with build status
- **Color-coded output** for better readability
- **Build timeout** (1 hour maximum)
- **Build history** (keeps last 10 builds)
- **Post-build actions** (success/failure notifications)

#### 🔄 Pipeline Stages

```
📋 Checkout
    ↓
🔧 Initialize
    ↓
📦 Backend: Dependencies
    ↓
🔍 Backend: Lint
    ↓
✅ Backend: Tests
    ↓
📦 Frontend: Dependencies
    ↓
🔍 Frontend: Lint
    ↓
🔨 Frontend: Build
    ↓
🐳 Docker: Build Images
    ↓
🧪 Smoke Tests
    ↓
📊 Generate Reports
```

---

## 🚀 Quick Start with Jenkins

### 1. Start Jenkins Server

#### Option A: Using the Batch File (Recommended for Windows)
```bash
# Run the batch file
urbanbank-start.bat

# Select: Option 1 (START All Services)
# Jenkins will be available after 2-3 minutes
```

#### Option B: Using Docker Compose
```bash
# Start Jenkins with full stack
docker compose -f docker-compose.jenkins.full.yml up -d

# Or just Jenkins
docker compose -f docker-compose.jenkins.full.yml up -d jenkins

# Wait 2-3 minutes for Jenkins to initialize
```

### 2. Access Jenkins Dashboard
```
URL: http://localhost:8081
Port: 8081
```
**Note:** Jenkins uses port 8081 (not 8080) to avoid collision with the Frontend service.

### 3. Configure Jenkins

#### First-Time Setup
1. Jenkins will prompt for unlock code
2. Check Jenkins logs for the unlock code:
   ```bash
   docker compose logs jenkins | grep -i "unlock"
   ```
3. Copy the code and paste into Jenkins
4. Install suggested plugins
5. Create admin user account

#### Install Required Plugins
1. Go to **Manage Jenkins** → **Manage Plugins**
2. Search for and install:
   - **Pipeline** (if not already installed)
   - **Docker Pipeline** (for Docker commands)
   - **Docker** (Docker integration)
   - **Git** (version control)
   - **Green Balls** (better build status display)
   - **AnsiColor** (colored console output)

---

## 📋 Creating a Pipeline Job

### Step 1: Create New Job
1. Click **New Item**
2. Enter job name: `UrbanBank-Pipeline`
3. Select **Pipeline**
4. Click **OK**

### Step 2: Configure Pipeline

#### Option A: Pipeline Script from SCM (Recommended)
1. Go to **Pipeline** section
2. Select **Pipeline script from SCM**
3. Configure Git:
   - **SCM**: Git
   - **Repository URL**: `https://github.com/your-repo/UrbanBank.git`
   - **Credentials**: Add if needed (private repos)
   - **Branch**: `*/main` (or your main branch)
   - **Script Path**: `Jenkinsfile` (default)
4. Save

#### Option B: Direct Pipeline Script
1. Go to **Pipeline** section
2. Select **Pipeline script**
3. Copy-paste the enhanced Jenkinsfile content
4. Save

### Step 3: Build Configuration

In the job configuration, scroll to **Build** section:

#### Build Parameters
```
RUN_TESTS (Checkbox)
  Default: ✓ Checked
  Effect: Runs linting and unit tests

BUILD_DOCKER (Checkbox)
  Default: ✓ Checked
  Effect: Builds Docker images
```

#### Triggers
1. **Poll SCM** (optional):
   - Schedule: `H/15 * * * *` (every 15 minutes)
   
2. **Webhook** (if using GitHub):
   - Push events trigger builds automatically

### Step 4: Save and Build
1. Click **Save**
2. Click **Build Now** to test
3. Monitor build progress in **Build History**

---

## 🔍 Pipeline Stages Explained

### 📋 Checkout
- **Purpose**: Clone source code from repository
- **Input**: Git repository URL
- **Output**: Source code in workspace
- **Duration**: 5-30 seconds
- **Failure**: Missing repository or authentication issues

### 🔧 Initialize
- **Purpose**: Display build environment information
- **Checks**: Docker version, Docker Compose version
- **Duration**: 2-3 seconds
- **Output**: Version numbers and build info

### 📦 Backend: Dependencies
- **Purpose**: Install Python dependencies
- **Command**: `pip install -r requirements.txt`
- **Duration**: 30-60 seconds
- **Failure**: Missing Python, pip, or requirement conflicts

### 🔍 Backend: Lint
- **Purpose**: Check code quality with Ruff
- **Command**: `ruff check .`
- **Duration**: 5-10 seconds
- **Output**: Code style violations (non-blocking)

### ✅ Backend: Tests
- **Purpose**: Run unit tests with pytest
- **Command**: `pytest . --cov=.`
- **Duration**: 20-60 seconds
- **Output**: Test results and coverage report
- **Note**: Non-blocking failures (--cov-report=term)

### 📦 Frontend: Dependencies
- **Purpose**: Install NPM packages
- **Command**: `npm ci --prefer-offline`
- **Duration**: 1-3 minutes (first run)
- **Duration**: 10-30 seconds (cached)

### 🔍 Frontend: Lint
- **Purpose**: Check JavaScript/TypeScript code quality
- **Command**: `npm run lint`
- **Duration**: 10-20 seconds
- **Output**: Linting violations

### 🔨 Frontend: Build
- **Purpose**: Build production-ready React bundle
- **Command**: `npm run build`
- **Duration**: 30-60 seconds
- **Output**: Optimized dist/ folder

### 🐳 Docker: Build Images
- **Purpose**: Create Docker images for deployment
- **Images Built**:
  - `urbanbank-backend:${BUILD_NUMBER}`
  - `urbanbank-frontend:${BUILD_NUMBER}`
- **Duration**: 1-3 minutes (first run)
- **Duration**: 30-60 seconds (cached)

### 🧪 Smoke Tests
- **Purpose**: Verify Docker images exist
- **Checks**: Image presence and tags
- **Duration**: 5 seconds

### 📊 Generate Reports
- **Purpose**: Display build artifacts
- **Output**: Docker images list

---

## 📊 Pipeline Parameters

### RUN_TESTS (Boolean)
```
Default: ✓ Checked (enabled)

When ENABLED:
  - Backend linting runs
  - Backend tests run
  - Frontend linting runs

When DISABLED:
  - Skips all tests
  - Speeds up build
  - Use for deployment-only builds
```

### BUILD_DOCKER (Boolean)
```
Default: ✓ Checked (enabled)

When ENABLED:
  - Backend Docker image built
  - Frontend Docker image built
  - Images tagged with build number

When DISABLED:
  - Skips Docker build
  - Speeds up build significantly
  - Use for CI checks only
```

---

## ✅ Build Success Indicators

### Green Build
```
✓✓✓ BUILD SUCCESSFUL ✓✓✓

Images ready:
  - urbanbank-backend:123
  - urbanbank-frontend:123
```

### Failed Build
```
✗✗✗ BUILD FAILED ✗✗✗

Check the logs above for details
```

---

## 🐛 Troubleshooting

### Issue: Build Hangs on "Checkout"
**Cause**: Git not configured or network issues
**Solution**:
```bash
# Check Jenkins workspace
docker compose exec jenkins cat /var/jenkins_home/config.xml

# Restart Jenkins
docker compose restart jenkins
```

### Issue: Backend Dependencies Fail
**Cause**: Python version mismatch or missing dependencies
**Solution**:
```bash
# Check Python version
docker compose exec jenkins python --version

# Should be 3.11 or higher
```

### Issue: Frontend Build Fails
**Cause**: Memory limits or missing Node
**Solution**:
```bash
# Increase Docker memory
# Docker Desktop → Settings → Resources → Memory: 12GB+

# Or: Run manually
docker compose exec jenkins npm install
docker compose exec jenkins npm run build
```

### Issue: Docker Build Fails
**Cause**: Docker daemon not accessible
**Solution**:
```bash
# Jenkins uses Docker-in-Docker (DinD)
# Verify DinD is running
docker compose ps | grep jenkins

# Check Docker access
docker compose exec jenkins docker version

# Restart Jenkins
docker compose down
docker compose up -d jenkins
```

### Issue: Builds Slow or Timeout
**Cause**: Resource constraints
**Solution**:
```yaml
# Increase allocated resources
# Docker Desktop Settings:
# - Memory: 12-16GB (from 8GB)
# - CPUs: 4 (from 2)
# - Disk: 100GB (from 50GB)
```

### Issue: Permission Denied on Docker
**Cause**: Jenkins user can't access Docker socket
**Solution**:
```bash
# Already configured in docker-compose.jenkins.full.yml
# Verify volume mount:
docker inspect jenkins | grep -A 5 Mounts
```

---

## 🔗 Next Steps After Pipeline

### After Successful Build

1. **Deploy Docker Images**
   ```bash
   # Push to registry
   docker push urbanbank-backend:123
   docker push urbanbank-frontend:123
   ```

2. **Deploy to Kubernetes** (Optional)
   ```bash
   kubectl set image deployment/backend backend=urbanbank-backend:123
   kubectl set image deployment/frontend frontend=urbanbank-frontend:123
   ```

3. **Run Smoke Tests**
   ```bash
   curl http://localhost:8000/health
   curl http://localhost:8080
   ```

4. **Monitor Deployment**
   - Check Prometheus: http://localhost:9090
   - Check Grafana: http://localhost:3001

### Integration with Other Tools

#### SonarQube Integration
```groovy
stage('SonarQube Scan') {
    steps {
        sh 'sonar-scanner -Dproject.settings=sonar-project.properties'
    }
}
```

#### Slack Notifications
```groovy
post {
    always {
        slackSend(channel: '#deployments', message: "Build ${BUILD_NUMBER} completed")
    }
}
```

#### GitHub Status Updates
```groovy
post {
    always {
        githubNotify(status: currentBuild.result, context: 'Jenkins CI')
    }
}
```

---

## 📈 Monitoring & Analytics

### Build Metrics
- **Success Rate**: Number of successful builds / total builds
- **Average Duration**: Average build time
- **Trend**: Success trend over time

### Access Analytics
1. Jenkins Dashboard → **UrbanBank-Pipeline**
2. Click **Trends** for graphical analytics
3. Click **Stage View** for stage-by-stage breakdown

### Optimization Tips
```
1. Use caching:
   - npm cache install
   - pip cache install

2. Parallel execution:
   - Run backend and frontend in parallel
   - Separate Docker image builds

3. Incremental builds:
   - Cache Docker layers
   - Cache npm packages
   - Use git shallow clone
```

---

## 🔐 Security Best Practices

### Credentials Management
```groovy
withCredentials([
    usernamePassword(credentialsId: 'docker-hub', variable: 'DOCKER_CREDS')
]) {
    sh 'docker login -u $DOCKER_CREDS_USR -p $DOCKER_CREDS_PSW'
}
```

### Secrets Storage
1. Configure Jenkins Credentials Store
2. Store sensitive data (API keys, passwords)
3. Reference in pipeline without exposing

### Image Scanning
```groovy
stage('Security Scan') {
    steps {
        sh 'trivy image urbanbank-backend:latest'
    }
}
```

---

## 📞 Support & Resources

### Jenkins Documentation
- [Jenkins Handbook](https://www.jenkins.io/doc/)
- [Pipeline Syntax](https://www.jenkins.io/doc/book/pipeline/)
- [Docker Integration](https://plugins.jenkins.io/docker-workflow/)

### Troubleshooting Logs
```bash
# View Jenkins logs
docker compose logs jenkins

# View Jenkins console output
# Jenkins Dashboard → Build → Console Output

# View Jenkins system logs
docker compose exec jenkins tail -f /var/log/jenkins/jenkins.log
```

---

**Version**: 1.0  
**Last Updated**: April 2026  
**Pipeline Type**: Declarative Pipeline
