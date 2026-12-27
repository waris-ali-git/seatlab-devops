def ci(String action) {
    sh "python -u ci.py ${action}"
}

pipeline {

    agent any

    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 90, unit: 'MINUTES')
    }

    triggers {
        githubPush()
    }

    environment {
        HUB_USER = 'warisali001'
        RUN_LOAD = 'yes'
        SEAT_DRIVER = 'minikube'
    }

    stages {

        stage('Code Fetch') {
            steps {
                deleteDir()

                script {
                    def rev = checkout scm

                    env.TAG = rev.GIT_COMMIT.take(10) +
                              "-" + env.BUILD_NUMBER

                    echo "Repository ${rev.GIT_URL}"
                    echo "Branch ${rev.GIT_BRANCH}"
                    echo "Commit ${rev.GIT_COMMIT}"

                    ci 'check'
                }
            }
        }

        stage('Delivery Pipeline') {

            when {
                expression {
                    env.BUILD_NUMBER != '1'
                }
            }

            stages {

                stage('Build') {
                    agent {
                        docker {
                            image 'python:3.12-slim'
                            reuseNode true
                        }
                    }

                    steps {
                        sh '''
                            python -m venv /tmp/buildenv

                            /tmp/buildenv/bin/pip install \
                            -r booking/requirements.txt \
                            -r catalog/requirements.txt \
                            -r web/requirements.txt

                            /tmp/buildenv/bin/python \
                            -m compileall booking catalog web
                        '''
                    }
                }

                stage('Unit Tests') {
                    steps {
                        script {
                            ci 'unit'
                        }
                    }
                    post {
                        always {
                            junit 'artifacts/unit.xml'
                        }
                    }
                }

                stage('Docker Images') {
                    steps {
                        script {
                            ci 'build'
                            ci 'images'
                        }
                    }
                }

                stage('Functional Tests') {
                    steps {
                        script {
                            ci 'functional'
                        }
                    }

                    post {
                        always {
                            junit testResults:
                                'artifacts/functional.xml',
                                allowEmptyResults: true
                        }
                    }
                }

                stage('Docker Hub') {
                    steps {
                        script {
                            docker.withRegistry(
                                '',
                                'seatlab-hub'
                            ) {
                                ci 'publish'
                            }
                        }
                    }
                }

                stage('Kubernetes') {
                    steps {
                        script {
                            ci 'deploy'
                        }
                    }
                }

                stage('Monitoring') {
                    steps {
                        script {
                            ci 'monitor'
                        }
                    }
                }

                stage('Experiments') {
                    steps {
                        script {
                            ci 'experiment'
                        }
                    }
                }

                stage('Verification') {
                    steps {
                        sleep time: 600, unit: 'SECONDS'
                    }
                }
            }
        }
    }

    post {
        always {
            script {
                if (env.BUILD_NUMBER != '1'
                    && fileExists('ci.py')
                    && env.TAG) {

                    try {
                        archiveArtifacts(
                            artifacts: 'artifacts/**',
                            allowEmptyArchive: true
                        )
                    } finally {
                        ci 'cleanup'
                    }
                }
            }
        }
    }
}
