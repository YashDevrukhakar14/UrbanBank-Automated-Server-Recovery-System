// UrbanBank CI/CD pipeline.
//
// Runs on a Jenkins controller/agent with Docker available (see jenkins/Dockerfile and
// docs/CI_CD_GUIDE.md). Language toolchains run inside pinned containers, so the agent
// only needs the Docker CLI. Every gate fails the build; nothing is swallowed.

pipeline {
  agent any

  parameters {
    choice(name: 'DEPLOY_TARGET', choices: ['none', 'kubernetes'], description: 'Deploy after a green build')
    booleanParam(name: 'RUN_E2E', defaultValue: false, description: 'Run Playwright journeys against the ephemeral stack')
  }

  options {
    timestamps()
    ansiColor('xterm')
    disableConcurrentBuilds()
    buildDiscarder(logRotator(numToKeepStr: '20', artifactNumToKeepStr: '5'))
    timeout(time: 60, unit: 'MINUTES')
  }

  environment {
    IMAGE_REGISTRY = 'urbanbank'
    IMAGE_TAG      = "${env.GIT_COMMIT ? env.GIT_COMMIT.take(12) : env.BUILD_NUMBER}"
    CI_PROJECT     = "urbanbank-ci-${env.BUILD_NUMBER}"
    PY_IMAGE       = 'python:3.11.9-slim-bookworm'
    NODE_IMAGE     = 'node:22.11.0-bookworm-slim'
    TRIVY_IMAGE    = 'aquasec/trivy:0.56.2'
  }

  stages {
    stage('Checkout') {
      steps {
        checkout scm
        sh 'git log -1 --format="%h %an %s"'
      }
    }

    stage('Validate environment') {
      options { timeout(time: 3, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          docker version --format 'docker {{.Server.Version}}'
          docker compose version
          test -f .env.example
          # Secrets must never be committed.
          if git ls-files | grep -E '(^|/)\\.env$|secret\\.local\\.yaml$|\\.pem$'; then
            echo "Tracked secret files found"; exit 1
          fi
          cp .env.example .env.ci
          python3 scripts/init_env.py --force >/dev/null && mv .env .env.ci
          docker compose --env-file .env.ci config --quiet
        '''
      }
    }

    stage('Backend: install, lint, test') {
      agent { docker { image 'python:3.11.9-slim-bookworm'; reuseNode true; args '-u root' } }
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        dir('backend') {
          sh '''
            set -eu
            python -m pip install --quiet --upgrade pip
            pip install --quiet -r requirements-dev.txt
            ruff check .
            pytest -q --cov --cov-report=xml:coverage.xml --junitxml=../reports/backend-junit.xml
          '''
        }
      }
      post {
        always {
          junit allowEmptyResults: false, testResults: 'reports/backend-junit.xml'
          recordCoverage(tools: [[parser: 'COBERTURA', pattern: 'backend/coverage.xml']], id: 'backend', name: 'Backend coverage')
        }
      }
    }

    stage('Backend: integration (PostgreSQL)') {
      options { timeout(time: 10, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          CI_PG_PASS=$(python3 -c 'import secrets;print(secrets.token_hex(12))')
          docker network create ${CI_PROJECT}-it
          docker run -d --name ${CI_PROJECT}-pg --network ${CI_PROJECT}-it \
            -e POSTGRES_PASSWORD=${CI_PG_PASS} -e POSTGRES_DB=urbanbank_test postgres:16.4-alpine3.20
          for i in $(seq 1 30); do docker exec ${CI_PROJECT}-pg pg_isready -U postgres && break; sleep 2; done
          docker run --rm --network ${CI_PROJECT}-it -v "$PWD/backend:/src" -w /src \
            -e DATABASE_URL=postgresql+asyncpg://postgres:${CI_PG_PASS}@${CI_PROJECT}-pg:5432/urbanbank_test \
            ${PY_IMAGE} sh -c "pip install --quiet -r requirements.txt && alembic upgrade head && alembic downgrade base && alembic upgrade head && python -m app.seed"
        '''
      }
      post {
        always { sh 'docker rm -f ${CI_PROJECT}-pg || true; docker network rm ${CI_PROJECT}-it || true' }
      }
    }

    stage('Frontend: install, lint, test, build') {
      agent { docker { image 'node:22.11.0-bookworm-slim'; reuseNode true; args '-u root' } }
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        dir('frontend') {
          sh '''
            set -eu
            npm ci --no-audit --no-fund
            npm run lint
            npm run typecheck
            npx vitest run --coverage --reporter=default --reporter=junit --outputFile.junit=../reports/frontend-junit.xml
            npm run build
          '''
        }
      }
      post {
        always {
          junit allowEmptyResults: false, testResults: 'reports/frontend-junit.xml'
          recordCoverage(tools: [[parser: 'COBERTURA', pattern: 'frontend/coverage/cobertura-coverage.xml']], id: 'frontend', name: 'Frontend coverage')
        }
        success { archiveArtifacts artifacts: 'frontend/dist/**', fingerprint: true }
      }
    }

    stage('Dependency audit') {
      options { timeout(time: 10, unit: 'MINUTES') }
      parallel {
        stage('Python (pip-audit)') {
          agent { docker { image 'python:3.11.9-slim-bookworm'; reuseNode true; args '-u root' } }
          steps {
            sh 'pip install --quiet pip-audit==2.10.1 && pip-audit -r backend/requirements.txt --strict'
          }
        }
        stage('Node (npm audit)') {
          agent { docker { image 'node:22.11.0-bookworm-slim'; reuseNode true; args '-u root' } }
          steps {
            // Production dependencies only; high and critical advisories fail the build.
            sh 'cd frontend && npm audit --omit=dev --audit-level=high'
          }
        }
      }
    }

    stage('Build images') {
      options { timeout(time: 20, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          docker build --pull -t ${IMAGE_REGISTRY}/backend:${IMAGE_TAG} -t ${IMAGE_REGISTRY}/backend:latest backend
          docker build --pull -t ${IMAGE_REGISTRY}/frontend:${IMAGE_TAG} -t ${IMAGE_REGISTRY}/frontend:latest frontend
          docker image ls ${IMAGE_REGISTRY}/*:${IMAGE_TAG} --format '{{.Repository}}:{{.Tag}} {{.Size}}' | tee reports/images.txt
        '''
      }
    }

    stage('Scan images (Trivy)') {
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          for img in backend frontend; do
            docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v trivy-cache:/root/.cache ${TRIVY_IMAGE} \
              image --severity CRITICAL --exit-code 1 --ignore-unfixed --no-progress ${IMAGE_REGISTRY}/${img}:${IMAGE_TAG}
          done
        '''
      }
    }

    stage('Deployment validation (ephemeral stack)') {
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          # Isolated project, no published ports clash: frontend on a random free port.
          export FRONTEND_PORT=0 PROMETHEUS_PORT=0 GRAFANA_PORT=0 SIM_TIME_SCALE=0.3
          docker compose -p ${CI_PROJECT} --env-file .env.ci up -d --no-build --wait --wait-timeout 300 \
            postgres migrate api worker frontend
          docker compose -p ${CI_PROJECT} --env-file .env.ci ps
        '''
      }
    }

    stage('Smoke test') {
      options { timeout(time: 10, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          PORT=$(docker compose -p ${CI_PROJECT} --env-file .env.ci port frontend 8080 | cut -d: -f2)
          export DEMO_USER_PASSWORD=$(grep '^DEMO_USER_PASSWORD=' .env.ci | cut -d= -f2-)
          python3 scripts/healthcheck.py --base http://localhost:${PORT} --no-observability --wait 120
          python3 scripts/smoke_test.py --base http://localhost:${PORT} | tee reports/smoke.txt
        '''
      }
    }

    stage('E2E (Playwright)') {
      when { expression { params.RUN_E2E } }
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        sh '''
          set -eu
          PORT=$(docker compose -p ${CI_PROJECT} --env-file .env.ci port frontend 8080 | cut -d: -f2)
          docker run --rm --network host -v "$PWD/frontend:/work" -w /work \
            -e E2E_BASE_URL=http://localhost:${PORT} \
            -e E2E_PASSWORD=$(grep '^DEMO_USER_PASSWORD=' .env.ci | cut -d= -f2-) \
            mcr.microsoft.com/playwright:v1.59.1-noble sh -c "npm ci --no-audit --no-fund && npx playwright test"
        '''
      }
      post { always { junit allowEmptyResults: true, testResults: 'frontend/test-results/e2e-junit.xml' } }
    }

    stage('Deploy') {
      when { expression { params.DEPLOY_TARGET != 'none' } }
      options { timeout(time: 15, unit: 'MINUTES') }
      steps {
        script {
          sh '''
            set -eu
            kubectl version --client
            kubectl cluster-info >/dev/null || { echo "No reachable Kubernetes cluster; refusing to report a deployment"; exit 1; }
            kubectl -n urbanbank get deploy api -o jsonpath='{.spec.template.spec.containers[0].image}' > reports/previous-image.txt 2>/dev/null || true
            cd k8s/overlays/local && kustomize edit set image urbanbank/backend=urbanbank/backend:${IMAGE_TAG} urbanbank/frontend=urbanbank/frontend:${IMAGE_TAG} && cd -
            kubectl apply -k k8s/overlays/local
            if ! kubectl -n urbanbank rollout status deploy/api --timeout=180s || ! kubectl -n urbanbank rollout status deploy/frontend --timeout=180s; then
              echo "Rollout failed; rolling back"
              kubectl -n urbanbank rollout undo deploy/api; kubectl -n urbanbank rollout undo deploy/frontend; kubectl -n urbanbank rollout undo deploy/worker
              exit 1
            fi
          '''
        }
      }
    }
  }

  post {
    always {
      sh 'docker compose -p ${CI_PROJECT} --env-file .env.ci down -v --remove-orphans || true; rm -f .env.ci'
      archiveArtifacts artifacts: 'reports/**', allowEmptyArchive: true
    }
    success { echo "UrbanBank ${IMAGE_TAG}: all gates passed${params.DEPLOY_TARGET != 'none' ? ', deployed to ' + params.DEPLOY_TARGET : ''}." }
    failure { echo "UrbanBank ${IMAGE_TAG}: pipeline failed — see the stage log above." }
  }
}
