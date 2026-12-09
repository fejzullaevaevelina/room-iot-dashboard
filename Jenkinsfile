pipeline {
    agent any

    stages {
        stage('Test') {
            steps {
                sh 'python3 -m pytest -v || python -m pytest -v'
            }
        }
        stage('Build Docker Image') {
            steps {
                sh 'docker build -t room-iot-dashboard:${BUILD_NUMBER} -t room-iot-dashboard:latest .'
            }
        }
    }
}
