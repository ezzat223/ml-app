// This loads a Jenkins Shared Library named lab.
// Shared Libraries allow you to extract reusable pipeline functionality into separate Groovy files.
// Instead of implementing every security scan, image build, and deployment operation directly inside the Jenkinsfile, you've encapsulated them in reusable functions.
// For example, these functions are not standard Jenkins pipeline steps: semgrepScan(), trivySource(), sonarGate(), buildAndScan(), pushImage(), gitopsSetVersion(), smokeTest()
// The _ is the conventional way to load the library without assigning it to a variable.
@Library('lab') _

pipeline {
  // Define the Kubernetes agent
  // defaultContainer 'python': This tells Jenkins that shell steps should execute in the python container by default.
  agent { kubernetes { yamlFile 'ci/agent.yaml'; defaultContainer 'python' } }
  options {
    disableConcurrentBuilds() // Prevents two builds of this pipeline from running concurrently.
    timeout(time: 30, unit: 'MINUTES')
    buildDiscarder(logRotator(numToKeepStr: '20'))  // Retains only the latest 20 builds' history/artifacts according to the configured retention policy.
  }
  environment {
    IMAGE_TAG = "${BUILD_NUMBER}-${GIT_COMMIT.take(7)}"
    MODEL_VERSION = "m${BUILD_NUMBER}-${GIT_COMMIT.take(7)}"
  }
  stages {
    // 1. Create virtual environment and install locked dependencies.
    stage('Prepare') {
      steps { sh 'python -m venv /tmp/venv && pip install -q --disable-pip-version-check --require-hashes -r requirements-dev.txt' }
    }
    // 2. Lint, tests, Semgrep, and Trivy source scanning.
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
    // 3. Analyze code quality and enforce the quality gate.
    // Community Build analyses one branch per project, so pull requests share a second project.
    stage('SonarQube gate') { steps { sonarGate(env.CHANGE_ID ? 'ml-app-pr' : 'ml-app') } }
    // 4. Train model, evaluate metrics, and validate acceptance criteria.
    stage('Model gate') {
      steps {
        script { env.MODEL_SHA256 = sh(script: 'PYTHONPATH=src python -m mlapp.cli train --out dist', returnStdout: true).trim() }
        sh 'cat dist/metrics.json; PYTHONPATH=src python -m mlapp.cli gate --metrics dist/metrics.json'
        archiveArtifacts 'dist/metrics.json'
      }
    }
    // 5. Build the application container and scan it.
    stage('Build and scan image') { steps { buildAndScan(env.IMAGE_TAG) } }

    // 6. Publish model artifacts and push the image.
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
    // 7. Update GitOps configuration and execute smoke tests.
    stage('Deploy to dev') {
      when { branch 'main' }
      steps {
        gitopsSetVersion(env: 'dev', imageTag: env.IMAGE_TAG, modelVersion: env.MODEL_VERSION, modelSha256: env.MODEL_SHA256)
        smokeTest(url: 'http://ml-app.ml-app-dev.svc.cluster.local:8000', imageTag: env.IMAGE_TAG, modelVersion: env.MODEL_VERSION)
      }
    }
  }
}
