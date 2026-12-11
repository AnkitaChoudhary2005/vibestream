
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        IMAGE_NAME = 'vibestream'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Load Environment') {
            steps {
                script {
                    def props = readProperties file: '.env'
                    env.SONAR_PROJECT_KEY = props.SONAR_PROJECT_KEY

                    if (!env.SONAR_PROJECT_KEY?.trim()) {
                        error 'SONAR_PROJECT_KEY is missing in .env'
                    }
                }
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
                sh 'docker compose build backend'
            }
        }

        stage('Trivy Image Scan') {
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
                sh 'docker compose up -d --remove-orphans'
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
