pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        // Replace with the image name that `docker compose config --images` shows for your backend
        IMAGE_NAME = 'vibes-backend'
        SONAR_PROJECT_KEY = 'vibes'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('SonarQube Analysis') {
            steps {
                withSonarQubeEnv('sonarqube') {
                    sh """
                        ${tool 'sonar-scanner'}/bin/sonar-scanner \
                          -Dsonar.projectKey=${SONAR_PROJECT_KEY} \
                          -Dsonar.sources=backend,frontend \
                          -Dsonar.python.version=3.11
                    """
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

        stage('Trivy Filesystem Scan') {
            steps {
                sh 'trivy fs --severity HIGH,CRITICAL --exit-code 0 .'
            }
        }

        stage('Docker Build') {
            steps {
                sh 'docker compose build'
            }
        }

        stage('Trivy Image Scan') {
            steps {
                sh "trivy image --severity CRITICAL --ignore-unfixed --exit-code 1 ${IMAGE_NAME}:latest"
            }
        }

        stage('Deploy') {
            when {
                expression { env.GIT_BRANCH?.endsWith('main') }
            }
            steps {
                sh 'docker compose up -d'
            }
        }
    }

    post {
        always {
            sh 'docker image prune -f'
        }
        success {
            echo 'Pipeline completed successfully.'
        }
        failure {
            echo 'Pipeline failed. Check the stage logs above.'
        }
    }
}
