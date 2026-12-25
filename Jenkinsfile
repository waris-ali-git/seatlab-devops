def stepCI(String action) {
    if (isUnix()) {
        sh "python ci.py ${action}"
    } else {
        bat "python ci.py ${action}"
    }
}

pipeline {
    agent any
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 35, unit: 'MINUTES')
    }
    triggers { githubPush() }
    stages {
        stage('Fetch') {
            steps {
                deleteDir()
                script {
                    def rev = checkout scm
                    env.TAG = rev.GIT_COMMIT.take(10) + "-" + env.BUILD_NUMBER
                    echo "Checked out ${rev.GIT_URL}"
                    echo "Branch ${rev.GIT_BRANCH} at ${rev.GIT_COMMIT}"
                }
                stepCI 'check'
            }
        }
        stage('Build') {
            steps { stepCI 'build' }
        }
        stage('Unit tests') {
            steps { stepCI 'unit' }
            post { always { junit 'artifacts/unit.xml' } }
        }
        stage('Images') {
            steps {
                stepCI 'images'
                script {
                    if (env.HUB_USER) {
                        docker.withRegistry('', 'seatlab-hub') {
                            stepCI 'publish'
                        }
                    } else {
                        echo 'Local mode. Images will load directly into the node.'
                    }
                }
            }
        }
        stage('Selenium') {
            steps { stepCI 'functional' }
            post { always { junit 'artifacts/functional.xml' } }
        }
        stage('Kubernetes') {
            steps { stepCI 'deploy' }
        }
        stage('Monitoring') {
            steps { stepCI 'monitor' }
        }
        stage('Experiments') {
            when { expression { env.RUN_LOAD == 'yes' } }
            steps { stepCI 'experiment' }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'artifacts/**', allowEmptyArchive: true
            script {
                if (fileExists('ci.py') && env.TAG) {
                    sleep time: (env.SEAT_VERIFY ?: '180').toInteger(),
                          unit: 'SECONDS'
                    stepCI 'cleanup'
                }
            }
        }
    }
}
