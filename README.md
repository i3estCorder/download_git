# Vendor Git Incremental Synchronizer (`gitsync`)

[![Python 3.7+](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Zero-Dependency](https://img.shields.io/badge/Dependencies-Zero-brightgreen.svg)]()

**Vendor Git Incremental Synchronizer**는 외부 벤더사(Vendor) Git 원격 저장소로부터 코드를 증분(Incremental) 방식으로 동기화하되, 매번 `rm -rf` 후 전체 `git clone`을 수행한 것과 **동일한 100% 무결성**을 보장하는 Python 3 기반 데브옵스 자동화 도구입니다.

---

## 💡 주요 특징 (Key Features)

1. **100% 무결성 증분 동기화 (Incremental Sync with 100% Integrity)**
   - `git fetch --prune --prune-tags origin`
   - `git reset --hard origin/<branch>` (원격 Force-push/Rebase 완벽 대응)
   - `git clean -ffdx` (추적되지 않는 파일, `.gitignore` 빌드 아티팩트 완벽 제거)
   - Git Submodule 및 Git LFS 지원
2. **Fail-Safe & Self-Healing 복구 시스템**
   - 비정상 종료로 인한 잔여 `.git/*.lock` 파일 자동 탐색 및 안전 삭제
   - `git fsck` 기반 Object DB 손상 및 Remote URL 불일치 자동 감지
   - 무결성 훼손 시 안전하게 대상 디렉터리를 정돈하고 **Fresh Clone으로 자동 복구**
3. **Zero External Dependencies**
   - 써드파티 라이브러리(`GitPython` 등) 설치 불필요
   - Python 3 표준 라이브러리(`subprocess`, `pathlib`, `shutil`, `argparse`, `unittest` 등)만으로 작동

---

## 🛠️ 요구 사항 (Requirements)

- **Python 3.7+**
- **Git CLI 2.20+**

---

## 🚀 사용법 (Usage)

### CLI 기본 실행

```bash
# 기본 동기화 (main 브랜치, 서브모듈 자동 포함)
python3 main.py --url https://github.com/vendor/repo.git --dir /path/to/local/workspace

# 상세 파라미터 지정 실행
python3 main.py \
  --url git@github.com:vendor/project.git \
  --dir /var/workspace/project \
  --branch release/2.0 \
  --depth 1 \
  --lfs \
  --verbose
```

### CLI 옵션 상세 안내

| 파라미터 | 단축키 | 필수 여부 | 기본값 | 설명 |
|---|---|---|---|---|
| `--url` | - | **필수** | - | 원격 Git 저장소 URL (HTTPS/SSH) |
| `--dir` | - | **필수** | - | 동기화 대상 로컬 디렉터리 경로 |
| `--branch` | `--tag`, `--ref`, `--revision` | 선택 | `main` | 동기화할 대상 브랜치, 태그, 커밋 해시 또는 Ref |
| `--depth` | - | 선택 | `None` | Shallow Fetch 깊이 (예: `1`). 생략 시 전체 히스토리 |
| `--no-submodules` | - | 선택 | `False` | Submodule 재귀 업데이트 비활성화 |
| `--lfs` | - | 선택 | `False` | Git LFS 아티팩트 다운로드(`git lfs pull`) 활성화 |
| `--timeout` | - | 선택 | `600` | 개별 Git 명령어 타임아웃 (초) |
| `--verbose` | `-v` | 선택 | `False` | Detailed DEBUG 로깅 활성화 |

---

## 🧪 테스트 실행 (Running Tests)

TDD 기반으로 작성된 30여 개의 단위(Unit) 및 통합(Integration) 테스트 스위트를 실행할 수 있습니다:

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```

---

## 🔗 CI/CD 파이프라인 연동 예제 (CI/CD Integration)

### 1. Jenkins Pipeline (`Jenkinsfile`)

```groovy
pipeline {
    agent any
    environment {
        VENDOR_REPO_URL = 'https://github.com/vendor-corp/core-sdk.git'
        TARGET_DIR      = "${WORKSPACE}/vendor/core-sdk"
    }
    stages {
        stage('Vendor Sync') {
            steps {
                sh '''
                    python3 main.py \
                        --url "${VENDOR_REPO_URL}" \
                        --dir "${TARGET_DIR}" \
                        --branch main \
                        --verbose
                '''
            }
        }
        stage('Build & Test') {
            steps {
                dir("${TARGET_DIR}") {
                    sh 'make build'
                }
            }
        }
    }
}
```

### 2. GitHub Actions (`.github/workflows/vendor_sync.yml`)

```yaml
name: Vendor Synchronization Pipeline

on:
  schedule:
    - cron: '0 */6 * * *' # 6시간마다 주기적 실행
  workflow_dispatch:

jobs:
  sync-and-build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Tool Repository
        uses: actions/checkout@v4

      - name: Set up Python 3.x
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'

      - name: Synchronize Vendor Repository
        run: |
          python3 main.py \
            --url https://github.com/vendor-corp/core-sdk.git \
            --dir ./vendor_code \
            --branch release-v1.0 \
            --verbose

      - name: Run Build inside Synchronized Code
        run: |
          cd ./vendor_code
          echo "Building synchronized codebase..."
```

### 3. GitLab CI (`.gitlab-ci.yml`)

```yaml
stages:
  - sync
  - test

vendor_sync_job:
  stage: sync
  script:
    - python3 main.py --url https://gitlab.com/vendor/framework.git --dir ./vendor_framework --branch master
  artifacts:
    paths:
      - vendor_framework/
    expire_in: 1 day
```
