// Runs the PARA-101 tests, compares failures with the last pass, keeps the report.
pipeline {
    agent any

    parameters {
        booleanParam(name: 'USE_AI', defaultValue: true,
            description: 'Let the AI analyse failures (needs the openai-api-key credential)')
    }

    triggers {
        cron('H 1 * * *')      // every night, around 1 AM
        pollSCM('H/2 * * * *') // and within about two minutes of a push
    }

    options { disableConcurrentBuilds() }  // two runs would share the baseline

    environment {
        // Jenkins starts with a short PATH, so add where node and python live.
        PATH = "/usr/local/bin:/opt/homebrew/bin:/opt/anaconda3/bin:${env.PATH}"
        APP = '.'
    }

    stages {
        stage('Install') {
            steps {
                dir(env.APP) {
                    sh 'python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt'
                    dir('playwright') {
                        sh 'npm ci'
                    }
                }
            }
        }

        stage('Test and triage') {
            steps {
                dir(env.APP) {
                    // never publish the report of an earlier build
                    sh 'rm -f playwright/triage-results.json playwright/triage-report.html'
                    script {
                        if (params.USE_AI) {
                            withCredentials([string(credentialsId: 'openai-api-key',
                                                    variable: 'OPENAI_API_KEY')]) {
                                sh '.venv/bin/python -m src.triage all'
                            }
                        } else {
                            sh '.venv/bin/python -m src.triage all --no-ai'
                        }
                        // Yellow build when a test failed
                        if (sh(returnStatus: true,
                               script: 'grep -q \'"status": "fail"\' playwright/triage-results.json') == 0) {
                            unstable('Some tests failed. See triage-report.html.')
                        }
                    }
                }
            }
        }
    }

    post {
        always {
            junit allowEmptyResults: true, testResults: 'playwright/test-results.xml'
            archiveArtifacts allowEmptyArchive: true,
                artifacts: 'playwright/triage-report.html, playwright/triage-results.json, playwright/playwright-report/**'
            // Show this build on the hosted dashboard. A problem here does not fail the build.
            sh 'test ! -f playwright/triage-results.json || .venv/bin/python -m src.publish_report "$JOB_NAME" || echo "Could not publish the report"'
        }
    }
}
