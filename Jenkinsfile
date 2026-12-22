@Library('lab') _

pipeline {
  agent { kubernetes { yamlFile 'ci/agent.yaml'; defaultContainer 'python' } }
  options {
    disableConcurrentBuilds()
    timeout(time: 30, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '20'))
    timestamps()
  }
  environment {
    IMAGE_TAG = "${BUILD_NUMBER}-${GIT_COMMIT.take(7)}"
    MODEL_VERSION = "m${BUILD_NUMBER}-${GIT_COMMIT.take(7)}"
    PATH = "/tmp/venv/bin:${PATH}"
  }
  stages {
    stage('Prepare') {
      steps { sh 'python -m venv /tmp/venv && pip install -q --disable-pip-version-check --require-hashes -r requirements-dev.txt' }
    }
    stage('Check') {
      parallel {
        stage('Lint') { steps { sh 'ruff check . && ruff format --check .' } }
        stage('Tests') {
          steps { sh 'pytest -q -p no:cacheprovider --junitxml=junit.xml --cov=mlapp --cov-report=xml' }
          post {
            always {
              junit 'junit.xml'
              recordCoverage tools: [[parser: 'COBERTURA', pattern: 'coverage.xml']]
            }
          }
        }
        stage('Semgrep') { steps { semgrepScan() } }
        stage('Trivy source') { steps { trivySource() } }
      }
    }
    // Community Build analyses one branch per project, so pull requests share a second project.
    stage('SonarQube gate') { steps { sonarGate(env.CHANGE_ID ? 'ml-app-pr' : 'ml-app') } }
    stage('Model gate') {
      steps {
        script { env.MODEL_SHA256 = sh(script: 'PYTHONPATH=src python -m mlapp.cli train --out dist', returnStdout: true).trim() }
        sh 'cat dist/metrics.json; PYTHONPATH=src python -m mlapp.cli gate --metrics dist/metrics.json'
        archiveArtifacts 'dist/metrics.json'
      }
    }
    stage('Build and scan image') { steps { buildAndScan(env.IMAGE_TAG) } }

    // Everything above also runs on pull requests. Everything below changes something.
    stage('Publish') {
      when { branch 'main' }
      steps {
        withCredentials([usernamePassword(credentialsId: 'nexus-ci-dev', usernameVariable: 'NEXUS_USER', passwordVariable: 'NEXUS_PASSWORD')]) {
          sh 'NEXUS_URL=http://nexus.nexus.svc.cluster.local:8081 PYTHONPATH=src python -m mlapp.cli publish --repo ml-models-dev --version "$MODEL_VERSION" --dir dist'
        }
        pushImage(env.IMAGE_TAG)
      }
    }
    stage('Deploy to dev') {
      when { branch 'main' }
      steps {
        gitopsSetVersion(env: 'dev', imageTag: env.IMAGE_TAG, modelVersion: env.MODEL_VERSION, modelSha256: env.MODEL_SHA256)
        smokeTest(url: 'http://ml-app.ml-app-dev.svc.cluster.local:8000', imageTag: env.IMAGE_TAG, modelVersion: env.MODEL_VERSION)
      }
    }
  }
}
