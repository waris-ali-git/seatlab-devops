def stepCI(String action) {
    if (isUnix()) {
        sh "python ci.py ${action}"
    } else {
        bat "python ci.py ${action}"
    }
}

pipeline {
    agent { label 'built-in' }
    environment {
    HUB_USER = 'warisali001'
    RUN_LOAD = 'yes'
    SEAT_VERIFY = '600'
    PYTHONUTF8 = '1'
    PATH = "C:\\Program Files\\Kubernetes\\Minikube;C:\\Users\\Waris Ali\\AppData\\Local\\venvs\\seatlab313\\Scripts;${env.PATH}"
}
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 90, unit: 'MINUTES')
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
    steps {
        stash name: 'source',
              includes: 'catalog/**,booking/**,web/**,common.py'

        script {
            node('seatlab-builder') {
                deleteDir()
                unstash 'source'

                sh '''
                    set -eu

                    python3 -m venv .venv

                    .venv/bin/python -m pip install \
                      -r catalog/requirements.txt \
                      -r booking/requirements.txt \
                      -r web/requirements.txt

                    .venv/bin/python -m compileall \
                      catalog booking web common.py
                '''
            }

            stepCI 'build'
        }
    }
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
