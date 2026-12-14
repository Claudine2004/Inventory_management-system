pipeline {
    agent any
    options {
        timestamps()
    }
    environment {
        ComSpec = 'C:\\Windows\\System32\\cmd.exe'
        SystemRoot = 'C:\\Windows'
    }
    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }
        stage('Install Dependencies') {
            steps {
                bat 'python -m pip install -r requirements.txt'
            }
        }
        stage('Run Automated Tests') {
            steps {
                bat 'python -m pytest -v --junitxml=test-results.xml'
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'test-results.xml'
                }
            }
        }
        stage('Build Docker Image') {
            steps {
                bat 'docker-compose build'
            }
        }
        stage('Deploy Application') {
            steps {
                bat 'docker-compose up -d'
            }
        }
        stage('Verify Deployment') {
            steps {
                bat 'docker-compose ps'
            }
        }
    }
}

