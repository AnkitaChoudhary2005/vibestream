
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        COMPOSE_PROJECT_NAME = 'vibes'
        SONAR_PROJECT_KEY = 'vibes'
    }

    stages {

        stage('Checkout') {
            steps {
                sh 'rm -f .env'
                checkout scm
            }
        }

        stage('Load Environment') {
            steps {
                withCredentials([
                    file(
                        credentialsId: 'vibestream-env',
                        variable: 'ENV_FILE'
                    )
                ]) {
                    sh '''
                        set +x
                        install -m 600 "$ENV_FILE" .env
                        test -s .env
                        echo "Environment file loaded."
                    '''
                }
            }
        }

        stage('Build & Test') {
            steps {
                sh '''
                    docker run --rm \
                      --volumes-from jenkins \
                      -w "$WORKSPACE" \
                      -e PYTHONPATH="$WORKSPACE/backend" \
                      -e DATABASE_URL=postgresql://test:test@localhost:5432/testdb \
                      python:3.11-slim \
                      sh -c "
                        rm -f .coverage coverage.xml &&
                        pip install --no-cache-dir \
                          -r backend/requirements.txt \
                          -r backend/requirements-dev.txt &&
                        python -m pytest -v backend/tests \
                          --cov=app \
                          --cov-report=term-missing \
                          --cov-report=xml:coverage.xml &&
                        test -s coverage.xml
                      "
                '''
            }
        }

        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'

                    withSonarQubeEnv('sonarqube') {
                        sh """
                            "${scannerHome}/bin/sonar-scanner" \
                            -Dsonar.projectKey=${env.SONAR_PROJECT_KEY} \
                            -Dsonar.sources=backend/app,frontend \
                            -Dsonar.tests=backend/tests \
                            -Dsonar.test.inclusions=backend/tests/**/*.py \
                            -Dsonar.python.version=3.11 \
                            -Dsonar.python.coverage.reportPaths=coverage.xml \
                            -Dsonar.exclusions=**/venv/**,**/__pycache__/**,**/*.pyc
                        """
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Docker Build') {
            steps {
                sh 'docker compose build backend nginx'
            }
        }

        stage('Deploy') {
            steps {
                sh 'docker compose up -d'
            }
        }

        stage('Health Check') {
            steps {
                sh '''
                    for i in 1 2 3 4 5 6; do
                        if docker exec vibestream-backend python -c \
                        "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=5)"; then
                            echo "VibeStream backend is healthy."
                            exit 0
                        fi

                        echo "Waiting for backend..."
                        sleep 5
                    done

                    echo "Health check failed."
                    exit 1
                '''
            }
        }
    }

    post {
        always {
            sh 'rm -f .env'
            echo 'Pipeline execution finished.'
        }

        success {
            echo 'VibeStream CI/CD completed successfully.'
        }

        failure {
            echo 'Pipeline failed. Check the failed stage.'
        }
    }
}
