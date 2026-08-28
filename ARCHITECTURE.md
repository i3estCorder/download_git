# Vendor Git Incremental Synchronizer - Architecture Document (`ARCHITECTURE.md`)

## 1. 아키텍처 개요 (Architecture Overview)

Vendor Git Incremental Synchronizer는 외부 벤더사의 Git 저장소를 최신 상태로 유지하면서 네트워크 및 디스크 I/O를 최소화하고, 100% 무결성을 보장하기 위한 Python 3 기반의 자동화 도구입니다.

써드파티 패키지에 의존하지 않는 **Zero-Dependency (표준 라이브러리 전용)** 원칙과 **SOLID 및 Clean Architecture** 원칙을 준수하여 설계되었습니다.

---

## 2. SOLID 원칙 적용 및 컴포넌트 구조

```
                  +-------------------------+
                  |     cli.py (Main)       |
                  +------------+------------+
                               |
                               v
                  +-------------------------+
                  |  GitSyncOrchestrator    |
                  +-----+-------------+-----+
                        |             |
       +----------------+             +-----------------+
       |                                                |
       v                                                v
+--------------+       +-------------------+    +---------------+
| GitRunner    |       | IntegrityVerifier |    | Fallback      |
| (CLI Execution|      | (Lock & Health)   |    | Handler       |
+--------------+       +-------------------+    +---------------+
```

### 각 컴포넌트의 역할과 책임 (Separation of Responsibilities)

1. **`models.py` (Data & Value Objects)**
   - `SyncConfig`: 동기화 설정값(URL, Target Dir, Branch/Ref, Depth, Submodule, LFS 등)을 담는 불변 객체.
   - `SyncResult` & `SyncStatus`: 동기화 수행 결과 및 상태 코드(SUCCESS_INCREMENTAL, SUCCESS_FRESH_CLONE, FAILED_UNRECOVERABLE 등) 정의.

2. **`git_runner.py` (`GitRunner`)**
   - **단일 책임(SRP)**: Low-level `git` CLI 명령어 실행 전담.
   - 비인터랙티브 환경 변수(`GIT_TERMINAL_PROMPT=0`) 주입, 타임아웃 제어, `stdout`/`stderr` 및 Exit Code 캡처.

3. **`verifier.py` (`IntegrityVerifier`)**
   - **단일 책임(SRP)**: 저장소 무결성 검증 및 사전 조건 점검.
   - `.git/*.lock` (잔여 락 파일) 자동 감지 및 정리.
   - `git fsck`를 통한 Git 객체 DB 손상 여부 감지.
   - 지정된 Remote URL과 로컬 저장소의 `origin` URL 일치성 검증.

4. **`fallback_handler.py` (`FallbackHandler`)**
   - **단일 책임(SRP)**: Self-healing 에러 복구 및 Fresh Clone 전담.
   - 로컬 디렉터리의 안전한 무조건 삭제(`shutil.rmtree`) 및 `git clone` 재실행.

5. **`orchestrator.py` (`GitSyncOrchestrator`)**
   - **단일 책임(SRP)**: 동기화 전체 라이프사이클 관리 및 흐름 제어.
   - Verifier, Runner, FallbackHandler를 조합하여 증분 동기화를 시도하고, 예외 발생 시 Fallback을 트리거.

---

## 3. 상태 전이 흐름도 (State Transition Diagram)

```mermaid
stateDiagram-v2
    [*] --> START
    START --> PreCheck: CLI 파라미터 & 경로 검증
    
    state "저장소 존재 여부" as CheckExist
    PreCheck --> CheckExist
    
    CheckExist --> FreshClone: 로컬 디렉터리 없음
    CheckExist --> InspectRepo: 로컬 .git 저장소 존재
    
    state InspectRepo {
        [*] --> LockCleanup: 잔여 .lock 파일 제거
        LockCleanup --> RemoteCheck: Remote URL 검증
        RemoteCheck --> HealthCheck: git fsck 검증
    }
    
    InspectRepo --> IncrementalSync: 무결성 검증 성공
    InspectRepo --> SelfHealingFallback: 무결성 검증 실패 (손상/불일치)
    
    state IncrementalSync {
        [*] --> GitFetch: git fetch --prune --prune-tags
        GitFetch --> GitReset: git reset --hard origin/<ref>
        GitReset --> GitClean: git clean -ffdx
        GitClean --> SubmoduleUpdate: git submodule update --init --recursive
        SubmoduleUpdate --> LFSPull: git lfs pull (선택)
    }
    
    IncrementalSync --> SUCCESS_INCREMENTAL: 모든 단계 성공
    IncrementalSync --> SelfHealingFallback: 동기화 중 오류 발생
    
    state SelfHealingFallback {
        [*] --> PurgeDir: rm -rf target_dir
        PurgeDir --> FreshClone: git clone <url> <target>
    }
    
    FreshClone --> PostCloneSetup: Submodule/LFS 초기화
    PostCloneSetup --> SUCCESS_FRESH_CLONE: 성공
    PostCloneSetup --> FAILED_UNRECOVERABLE: 실패
    
    SUCCESS_INCREMENTAL --> [*]
    SUCCESS_FRESH_CLONE --> [*]
    FAILED_UNRECOVERABLE --> [*]
```

---

## 4. 무결성 보장 메커니즘 (100% Integrity Guarantee)

`rm -rf` 후 재클론한 상태와 100% 동일한 상태를 보장하기 위해 다음 4단계 명령어를 조합하여 실행합니다:

1. **`git fetch --prune --prune-tags origin`**
   - 원격 저장소에서 삭제된 브랜치/태그를 로컬 추적 브랜치에서도 즉시 삭제.
2. **`git reset --hard origin/<branch>`**
   - 로컬 작업 트리(Working Tree) 및 인덱스(Staging Area)를 원격 커밋 상태로 강제 맞춤.
   - 원격 저장소에서 Force-push나 Rebase가 발생했더라도 충돌 없이 원격 타겟 상태로 강제 복원.
3. **`git clean -ffdx`**
   - `-f`: force
   - `-f`: (이중 적용으로 강제력 향상)
   - `-d`: 추적되지 않는 디렉터리 삭제
   - `-x`: `.gitignore`에 의해 무시되는 빌드 아티팩트(`.o`, `.class`, `dist/` 등)까지 전량 완전 삭제
4. **`git submodule update --init --recursive --force`**
   - 서브모듈을 재귀적으로 초기화하고 최신 지정 커밋으로 강제 동기화.

---

## 5. Self-Healing & Fail-Safe 전략

| 장애 유형 | 감지 방식 | 자동 복구 (Self-Healing) 전략 |
|---|---|---|
| **Stale Lock File** | `.git/index.lock`, `HEAD.lock` 등 탐색 | 락 프로세스 생존 여부 확인 후 락 파일 자동 제거 후 진행 |
| **Git Object Corruption** | `git fsck --full` 실행 시 non-zero exit | 저장소 완전 삭제(`shutil.rmtree`) 후 Fresh `git clone` 수행 |
| **Remote URL Mismatch** | `git remote get-url origin` ≠ Target URL | 로컬 저장소 완전 삭제 후 지정된 URL로 Fresh `git clone` |
| **Network Interrupt during Fetch** | `git fetch` 명령어 실패 (TimeOut/Connection Refused) | 지정된 횟수만큼 재시도 후 실패 시 Clean Fallback |
| **Diverged / Corrupted Submodule** | `git submodule update` 에러 | `git submodule deinit -f --all` 후 재초기화 또는 Fresh Clone |
