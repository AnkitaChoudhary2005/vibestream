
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
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

       stage('Test') {
    steps {
        sh '''
            docker run --rm \
              -v "$WORKSPACE:/app" \
              -w /app \
              python:3.11-slim \
              sh -c "pip install -r backend/requirements.txt pytest && python -m pytest -v"
        '''
    }
}

        stage('Docker Build') {
            steps {
                sh '''
                    docker compose build backend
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
    }

    post {
        always {
            echo 'Pipeline execution finished.'
        }

        success {
            echo 'VibeStream CI pipeline completed successfully.'
        }

        failure {
            echo 'Pipeline failed. Check the failed stage.'
        }
    }
}
