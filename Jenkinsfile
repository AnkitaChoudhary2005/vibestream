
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

                        docker compose build backend
                    '''
                }
            }
        }

   
stage('Trivy Image Scan') {
    steps {
        sh '''
            echo "===== Docker Image ID ====="
            docker image inspect ${IMAGE_NAME}:latest --format '{{.Id}}'

            echo "===== Setuptools Version ====="
            docker run --rm --entrypoint python ${IMAGE_NAME}:latest \
              -c "import setuptools; print('Version:', setuptools.__version__); print('Location:', setuptools.__file__)"

            echo "===== Setuptools Files ====="
            docker run --rm --entrypoint sh ${IMAGE_NAME}:latest \
              -c "find /usr/local/lib/python3.11/site-packages -maxdepth 1 -iname 'setuptools*' -print"

            echo "===== Setuptools Metadata ====="
            docker run --rm --entrypoint sh ${IMAGE_NAME}:latest \
              -c "grep -H '^Version:' /usr/local/lib/python3.11/site-packages/setuptools-*.dist-info/METADATA"

            echo "===== Trivy Image Scan ====="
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
