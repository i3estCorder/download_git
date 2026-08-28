# Vendor Git Incremental Synchronizer - Development Roadmap & Plan (`plan.md`)

## 1. 개요 (Overview)
본 프로젝트는 외부 벤더사의 Git 저장소로부터 최신 코드를 100% 무결성을 보장하며 증분(Incremental) 방식으로 동기화하는 Python 3 기반 CLI 자동화 도구를 구축하는 것을 목표로 합니다.
기존의 `rm -rf` 후 전체 `git clone` 방식의 네트워크 및 시간 낭비를 제거하면서도, 부작용(잔여 빌드 파일, 락 파일, 오염된 커밋 히스토리 등)을 완벽히 방지합니다.

---

## 2. 세부 개발 단계 및 로드맵 (Detailed Roadmap)

### Phase 1: 아키텍처 설계 및 기본 문서화
- [x] 요구사항 분석 및 `implementation_plan.md` 승인
- [x] `plan.md` (로드맵 및 검증 시나리오) 작성
- [x] `ARCHITECTURE.md` (시스템 구조, 상태 전이도, 예외 복구 전략) 작성
- [x] `STATUS.md` (진행 상태 추적 대시보드) 구축

### Phase 2: TDD 기반 코어 모듈 구현 및 단위 테스트
- [ ] **Data Models (`gitsync/models.py`)**: `SyncConfig`, `SyncResult`, `SyncStatus` 데이터 클래스 및 Enum 정의
- [ ] **Git Execution Engine (`gitsync/git_runner.py`)**: `subprocess` 기반 비동기/동기 CLI 실행기, 타임아웃, 비인터랙티브 모드 처리
- [ ] **Integrity Verifier (`gitsync/verifier.py`)**: `index.lock` 등 잔여 락 파일 자동 감지/삭제, `git fsck` 무결성 검증, Remote URL 일치 여부 검사
- [ ] **Fallback Handler (`gitsync/fallback_handler.py`)**: 저장소 손상 감지 시 자동 `rm -rf` 및 Fresh Clone 수행 (Self-Healing)
- [ ] **Sync Orchestrator (`gitsync/orchestrator.py`)**: 증분 동기화(`git fetch --prune`, `git reset --hard`, `git clean -ffdx`, submodule/LFS) 및 Fallback 제어 로직 통합
- [ ] **CLI Entrypoint (`gitsync/cli.py`, `main.py`)**: `argparse` 파싱, 구조화된 로깅 및 Exit Code 제어

### Phase 3: 테스트 검증 (Unit & Integration Tests)
- [ ] Mock 기반 `unittest` 모듈별 단위 테스트 작성 및 통과
- [ ] 실제 로컬 Git 저장소(Temporary Git Repos) 대상 통합 테스트 작성 및 통과
  - 정상 증분 동기화 검증
  - Untracked/Ignored 빌드 아티팩트 제거 검증 (`git clean -ffdx`)
  - Remote Force-Push 대응 검증
  - 잔여 Lock 파일 자동 제거 및 복구 검증
  - `.git` 손상 시 Fresh Clone Fallback (Self-Healing) 검증

### Phase 4: 최종 문서화 및 검증
- [ ] `README.md`: 설치 방법, CLI 옵션, Jenkins/GitHub Actions/GitLab CI 파이프라인 연동 예제 작성
- [ ] `SUMMARY.md`: 구현 결과, 성능/효과 분석 및 유지보수 가이드 작성
- [ ] 전체 테스트 스위트 최종 실행 및 상태 업데이트 (`STATUS.md`)

---

## 3. 검증 시나리오 (Verification Scenarios)

| 시나리오 ID | 상황 (Given) | 수행 동작 (When) | 기대 결과 (Then) |
|---|---|---|---|
| **SC-01** | 정상적인 로컬 Git 저장소가 존재함 | `gitsync` 실행 | `git fetch --prune` 후 `git reset --hard`로 최신 상태 증분 업데이트 |
| **SC-02** | 로컬에 Untracked 파일 및 Build Artifact (`.o`, `.bin` 등) 존재 | `gitsync` 실행 | `git clean -ffdx`가 동작하여 원격과 100% 동일하게 깨끗한 상태 복원 |
| **SC-03** | 원격 저장소에서 Force-push / Rebase가 발생함 | `gitsync` 실행 | `git fetch --prune` 후 `origin/<target>`으로 Hard Reset 되어 충돌 없이 동기화 |
| **SC-04** | 비정상 종료로 인해 `.git/index.lock` 파일이 남아있음 | `gitsync` 실행 | Verifier가 락 파일을 감지하여 안전하게 삭제 후 정상 동기화 수행 |
| **SC-05** | `.git` 객체 파일이 손상됨 (`git fsck` 에러 발생) | `gitsync` 실행 | Fallback Handler가 작동하여 로컬 저장소 완전 삭제 후 Fresh Clone 수행 (Self-Healing) |
| **SC-06** | Remote URL이 변경되었거나 일치하지 않음 | `gitsync` 실행 | Remote URL 불일치 감지 후 Fresh Clone Fallback 수행 |
| **SC-07** | Git Submodule 및 LFS가 포함된 저장소 | `gitsync` 실행 | Submodule 재귀적 업데이트 및 LFS pull 정상 완료 |
