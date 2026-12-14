
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        IMAGE_NAME = 'vibestream'
        SONAR_PROJECT_KEY = 'vibes'
        COMPOSE_PROJECT_NAME = 'vibes'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Trivy Filesystem Scan') {
            steps {
                sh '''
                    trivy fs \
                      --scanners vuln,misconfig \
                      --severity HIGH,CRITICAL \
                      --exit-code 1 \
                      --skip-dirs venv \
                      --skip-files .env \
                      .
                '''
            }
        }

        stage('Docker Build') {
            steps {
                withCredentials([
                    string(credentialsId: 'vibestream-db-password',
                           variable: 'POSTGRES_PASSWORD'),
                    string(credentialsId: 'vibestream-auth-secret',
                           variable: 'AUTH_SECRET_KEY')
                ]) {
                    sh '''
                        set +x
                        export POSTGRES_DB=vibestream_db
                        export POSTGRES_USER=vibestream_user
                        export DATABASE_URL="postgresql://vibestream_user:${POSTGRES_PASSWORD}@database:5432/vibestream_db"

                        docker compose build --no-cache backend
                    '''
                }
            }
        }

        stage('Setuptools Diagnostics') {
            steps {
                sh '''
                    echo "===== IMAGE ID ====="
                    docker image inspect ${IMAGE_NAME}:latest --format '{{.Id}}'

                    echo "===== PYTHON SETUPTOOLS VERSION ====="
                    docker run --rm --entrypoint python ${IMAGE_NAME}:latest \
                      -c "import setuptools; print(setuptools.__version__); print(setuptools.__file__)"

                    echo "===== ALL SETUPTOOLS METADATA ====="
                    docker run --rm --entrypoint sh ${IMAGE_NAME}:latest \
                      -c "find /usr/local/lib/python3.11/site-packages -iname '*setuptools*' -print"

                    echo "===== METADATA VERSIONS ====="
                    docker run --rm --entrypoint sh ${IMAGE_NAME}:latest \
                      -c "find /usr/local/lib/python3.11/site-packages -iname 'METADATA' -path '*setuptools*' -exec grep -H '^Version:' {} \\;"

                    echo "===== PIP SHOW ====="
                    docker run --rm --entrypoint python ${IMAGE_NAME}:latest \
                      -m pip show setuptools
                '''
            }
        }

        stage('Trivy Image Report') {
            steps {
                sh '''
                    echo "===== GENERATING FULL JSON REPORT ====="

                    trivy image \
                      --scanners vuln \
                      --format json \
                      --output trivy-image-report.json \
                      ${IMAGE_NAME}:latest

                    echo "===== SETUPTOOLS AND CVE DETAILS ====="

                    grep -ni -B 10 -A 20 \
                      -E 'setuptools|CVE-2025-47273' \
                      trivy-image-report.json || true

                    echo "===== REPORT SAVED ====="
                    ls -lh trivy-image-report.json
                '''

                archiveArtifacts artifacts: 'trivy-image-report.json',
                                 allowEmptyArchive: true
            }
        }

        stage('Trivy Image Security Gate') {
            steps {
                sh '''
                    trivy image \
                      --severity HIGH,CRITICAL \
                      --ignore-unfixed \
                      --exit-code 1 \
                      ${IMAGE_NAME}:latest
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
                            -Dsonar.sources=backend,frontend \
                            -Dsonar.python.version=3.11 \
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

        stage('Deploy') {
            when {
                branch 'main'
            }
            steps {
                withCredentials([
                    string(credentialsId: 'vibestream-db-password',
                           variable: 'POSTGRES_PASSWORD'),
                    string(credentialsId: 'vibestream-auth-secret',
                           variable: 'AUTH_SECRET_KEY')
                ]) {
                    sh '''
                        set +x
                        export POSTGRES_DB=vibestream_db
                        export POSTGRES_USER=vibestream_user
                        export DATABASE_URL="postgresql://vibestream_user:${POSTGRES_PASSWORD}@database:5432/vibestream_db"
                        export AUTH_SECRET_KEY="${AUTH_SECRET_KEY}"

                        docker compose up -d --remove-orphans
                    '''
                }
            }
        }
    }

    post {
        always {
            echo 'Pipeline execution finished. Review scan reports and stage logs.'
        }

        success {
            echo 'VibeStream CI/CD pipeline completed successfully.'
        }

        failure {
            echo 'Pipeline failed. Check the failed stage and security findings.'
        }
    }
}
