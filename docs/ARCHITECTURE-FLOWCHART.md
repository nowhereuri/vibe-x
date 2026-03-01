# VIBE-X 아키텍처 흐름도

AI Team Intelligence & Collaboration Platform — 5-Layer 전체 흐름

---

## 전체 구조 개요

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                     │
│   Layer 5   Team Intelligence Dashboard    ← 웹 대시보드 + API     │
│   ─────────────────────────────────────────────────────────────     │
│   Layer 4   Collaboration Orchestrator     ← 팀 협업 + 충돌 감지   │
│   ─────────────────────────────────────────────────────────────     │
│   Layer 3   Multi-Agent Quality Gate       ← 6단계 품질 파이프라인 │
│   ─────────────────────────────────────────────────────────────     │
│   Layer 2   RAG Memory Engine              ← 코드 검색 + 벡터 DB  │
│   ─────────────────────────────────────────────────────────────     │
│   Layer 1   Structured Prompts (PACT-D)    ← 팀 규칙 + 문서       │
│                                                                     │
│   shared    config.py / types.py / logger.py  ← 공통 모듈          │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

**의존성 규칙**: 상위 레이어 → 하위 레이어만 참조 가능 (역방향 금지)

```
Layer 5 → 4, 3, 2, 1, shared
Layer 4 → 3, 2, 1, shared
Layer 3 → 2, 1, shared
Layer 2 → 1, shared
Layer 1 → shared만
```

---

## Layer 1: Structured Prompts (PACT-D)

> 팀 규칙, 코딩 표준, 아키텍처 결정을 문서화

```
┌───────────────────────────────────────────────────────┐
│                    Layer 1 — 문서 계층                  │
│                                                         │
│  templates/pact-d.md         PACT-D 프롬프트 프레임워크 │
│  coding-rules.md             코딩 규칙 (50개 패턴)      │
│  project-definition.md       프로젝트 정의서             │
│  architecture-map.md         5-Layer 아키텍처 명세       │
│  docs/adr/*.md               아키텍처 결정 기록 (ADR)    │
│  memory.md                   AI 세션 컨텍스트 로그       │
│                                                         │
└───────────────────────────────────────────────────────┘
          │
          ▼
    AI에게 컨텍스트 제공
    Gate 2 (코딩 규칙 검사) 기준
    Gate 5 (아키텍처 검증) 기준
```

### PACT-D 프레임워크

```
P  Purpose        — 이 코드의 목적은 무엇인가?
A  Architecture   — 어떤 구조로 만드는가?
C  Constraints    — 제약 사항은?
T  Test           — 어떻게 테스트하는가?
D  Dependency     — 의존성은?
```

### 데이터 흐름

```
[개발자 작성] → [PACT-D 템플릿] → [구조화된 프롬프트] → [AI에 전달]
                      │
                      ├─→ coding-rules.md → Gate 2가 참조
                      ├─→ architecture-map.md → Gate 5가 참조
                      └─→ docs/adr/*.md → Gate 5가 참조
```

---

## Layer 2: RAG Memory Engine

> 코드를 벡터화하여 시맨틱 검색 제공

```
┌───────────────────────────────────────────────────────────────┐
│                      Layer 2 — RAG 엔진                       │
│                                                               │
│  vector_db.py      ChromaDB 벡터 저장소 래퍼                  │
│  chunker.py        코드 → 청크 분할 (함수/클래스/블록 단위)    │
│  indexer.py        프로젝트 전체 인덱싱 엔진                   │
│  searcher.py       시맨틱 코드 검색                            │
│  meta_generator.py .meta.json 파일 생성 (코드 의도 기록)       │
│  gate_basic.py     Gate 1-2 실행기 (문법 + 코딩 규칙)         │
│                                                               │
└───────────────────────────────────────────────────────────────┘
```

### 인덱싱 파이프라인

```
[소스 코드 파일들]
       │
       ▼
┌──────────────┐     ┌──────────────┐     ┌──────────────────┐
│  CodeChunker │────▶│  CodeChunk[] │────▶│  ChromaDB        │
│              │     │              │     │  (벡터 임베딩)    │
│  함수 단위    │     │  file_path   │     │                  │
│  클래스 단위  │     │  content     │     │  all-MiniLM-L6   │
│  블록 단위    │     │  start_line  │     │  v2 모델         │
│  50줄 제한    │     │  end_line    │     │                  │
└──────────────┘     │  chunk_type  │     └──────────────────┘
                     │  language    │            │
                     └──────────────┘            │
                                                 ▼
                                         .chromadb/ 저장
```

### 검색 파이프라인

```
[자연어 쿼리: "로그인 함수"]
       │
       ▼
┌──────────────────┐     ┌──────────────┐     ┌──────────────┐
│  CodeSearcher    │────▶│  ChromaDB    │────▶│ SearchResult │
│                  │     │  cosine 유사도│     │              │
│  search(query,   │     │  검색         │     │ file_path    │
│    top_k=10)     │     │              │     │ content      │
└──────────────────┘     └──────────────┘     │ distance     │
                                              │ relevance    │
                                              └──────────────┘
```

### Gate 1-2 (BasicGate)

```
[파일 입력]
     │
     ▼
┌─────────────────┐     ┌─────────────────┐
│  Gate 1: 문법   │────▶│  Gate 2: 규칙   │────▶ [GateResult]
│                 │     │                 │
│  구문 오류 검사  │     │  coding-rules   │
│  인코딩 확인     │     │  .md 기반 50개   │
│  import 유효성   │     │  패턴 검사       │
└─────────────────┘     └─────────────────┘
```

---

## Layer 3: Multi-Agent Quality Gate

> 6단계 순차 파이프라인으로 코드 품질 자동 검증

```
┌───────────────────────────────────────────────────────────────┐
│                  Layer 3 — 6-Gate 파이프라인                   │
│                                                               │
│  gate_runner.py         파이프라인 오케스트레이터              │
│  (gate_basic.py)        Gate 1-2: 문법 + 규칙 (L2에 위치)    │
│  integration_agent.py   Gate 3: 통합 테스트 영향 분석         │
│  review_agent.py        Gate 4: 보안/성능 리뷰               │
│  arch_agent.py          Gate 5: 아키텍처 규칙 검증            │
│  collision_agent.py     Gate 6: 팀원 충돌 감지               │
│                                                               │
└───────────────────────────────────────────────────────────────┘
```

### 6-Gate 순차 흐름

```
                    [개발자가 코드 제출]
                           │
                           ▼
              ┌────────────────────────┐
              │  Gate 1: 문법 검사      │  ← 구문 오류, 인코딩
              │  정책: STOP (실패시 중단) │
              └───────────┬────────────┘
                    PASS   │
                           ▼
              ┌────────────────────────┐
              │  Gate 2: 코딩 규칙      │  ← coding-rules.md 기반
              │  정책: STOP (실패시 중단) │
              └───────────┬────────────┘
                    PASS   │
                           ▼
              ┌────────────────────────┐
              │  Gate 3: 통합 테스트    │  ← 변경 파일의 영향 범위 분석
              │  정책: WARN (경고 후    │     관련 테스트 자동 실행
              │         계속 진행)      │
              └───────────┬────────────┘
                    PASS   │
                           ▼
              ┌────────────────────────┐
              │  Gate 4: 보안/성능      │  ← OWASP 패턴, 성능 안티패턴
              │  정책: WARN             │     하드코딩 비밀, eval, SQL인젝션
              └───────────┬────────────┘
                    PASS   │
                           ▼
              ┌────────────────────────┐
              │  Gate 5: 아키텍처 검증  │  ← 레이어 의존성, ADR 준수
              │  정책: WARN             │     네이밍 규칙, 구조 검증
              └───────────┬────────────┘
                    PASS   │
                           ▼
              ┌────────────────────────┐
              │  Gate 6: 충돌 감지      │  ← 팀원 작업 영역 겹침 확인
              │  정책: WARN             │     WorkZone 비교
              └───────────┬────────────┘
                           │
                           ▼
                  ┌─────────────────┐
                  │ PipelineResult  │
                  │                 │
                  │ gate_results[]  │
                  │ overall_status  │
                  │ summary         │
                  │ total_time      │
                  └─────────────────┘
```

### Gate 4 상세: 보안/성능 검사 패턴

```
보안 패턴 (OWASP):
  SEC-001  하드코딩된 비밀 (API키, 비밀번호)
  SEC-002  eval() / exec() 사용
  SEC-003  SQL 인젝션 위험
  SEC-004  XSS 취약점
  SEC-005  경로 조작
  SEC-006  안전하지 않은 역직렬화

성능 패턴:
  PERF-001  N+1 쿼리
  PERF-002  루프 내 I/O
  PERF-003  불필요한 sleep
  PERF-004  과도한 중첩 (depth > 4)
  PERF-005  불필요한 리스트 복사
```

### 실패 정책 요약

```
Gate  이름          실패시 동작
───── ───────────── ──────────────────
  1   문법 검사      STOP (즉시 중단)
  2   코딩 규칙      STOP (즉시 중단)
  3   통합 테스트    WARN (경고 후 계속)
  4   보안/성능      WARN (경고 후 계속)
  5   아키텍처       WARN (경고 후 계속)
  6   충돌 감지      WARN (경고 후 계속)
```

---

## Layer 4: Collaboration Orchestrator

> 팀원 간 작업 동기화, 충돌 감지, 설계 결정 자동 추출

```
┌───────────────────────────────────────────────────────────────┐
│                 Layer 4 — 협업 오케스트레이터                   │
│                                                               │
│  mcp_server.py          MCP 이벤트 버스 (Pub/Sub)             │
│  work_zone.py           작업 영역 선언/해제/충돌 감지          │
│  decision_extractor.py  설계 결정 자동 추출 → ADR 생성         │
│  file_watcher.py        파일 변경 실시간 감시 (watchdog)       │
│                                                               │
└───────────────────────────────────────────────────────────────┘
```

### 작업 영역 (Work Zone) 흐름

```
[Alice: "인증 모듈 작업 중"]
         │
         ▼
┌──────────────────┐
│  WorkZoneManager │
│  .declare()      │
│                  │
│  author: alice   │
│  files: [auth.py]│
│  desc: "OAuth2"  │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐     ┌──────────────────┐
│  겹침 감지        │────▶│  충돌 경고!       │
│                  │     │                  │
│  Bob도 auth.py   │     │  Alice ↔ Bob     │
│  작업 중?         │     │  auth.py 충돌     │
└──────────────────┘     └──────────────────┘
         │                        │
         ▼                        ▼
┌──────────────────┐     ┌──────────────────┐
│  MCP 브로드캐스트 │     │  대시보드 알림    │
│  ZONE_DECLARE    │     │  WebSocket 푸시   │
└──────────────────┘     └──────────────────┘
```

### 파일 워처 자동 영역 등록

```
[vibe-x watch --author alice --path .]
         │
         ▼
┌──────────────────────────────────────────┐
│  FileWatcher (watchdog)                   │
│                                           │
│  파일 변경 감지 (3초 디바운스)              │
│       │                                   │
│       ▼                                   │
│  자동 WorkZone 선언                        │
│       │                                   │
│       ▼                                   │
│  MCP 브로드캐스트 → 대시보드 실시간 반영    │
│       │                                   │
│       ▼                                   │
│  다른 팀원과 겹치면 → 충돌 경고             │
└──────────────────────────────────────────┘
```

### 설계 결정 자동 추출

```
[회의록 / 코드 리뷰 코멘트]
  "ChromaDB를 선택한 이유는 Python 통합이 쉬워서"
         │
         ▼
┌──────────────────────────┐
│  DecisionExtractor       │
│                          │
│  패턴 매칭:              │
│  "결정", "선택", "채택"   │
│  "대신", "이유", "때문"   │
│  "트레이드오프"           │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────┐
│  Decision 객체 생성       │
│                          │
│  title: "ChromaDB 선택"  │
│  rationale: "Python 통합" │
│  alternatives: [...]     │
│  confidence: 0.8         │
└────────────┬─────────────┘
             │
             ▼
┌──────────────────────────┐
│  ADR 파일 자동 생성       │
│                          │
│  docs/adr/004-chromadb   │
│  -vector-storage.md      │
└──────────────────────────┘
```

### MCP 메시지 타입

```
메시지 타입          발행 시점
──────────────────── ──────────────────────────
GATE_RESULT          파이프라인 실행 완료 후
ZONE_DECLARE         작업 영역 선언 시
ZONE_RELEASE         작업 영역 해제 시
COLLISION_ALERT      파일 충돌 감지 시
DECISION_FOUND       설계 결정 추출 시
CONTEXT_SYNC         컨텍스트 동기화 요청 시
HEALTH_CHECK         상태 확인 요청 시
```

---

## Layer 5: Team Intelligence Dashboard

> 웹 대시보드 + REST API + WebSocket 실시간 알림

```
┌───────────────────────────────────────────────────────────────┐
│                  Layer 5 — 대시보드 + API                      │
│                                                               │
│  app.py               FastAPI 백엔드 (50+ 엔드포인트)         │
│  metrics.py           건강도 / 활동 / 비용 메트릭 수집         │
│  alert_system.py      임계값 기반 알림 시스템                  │
│  auth.py              인증 + 역할 기반 접근 제어 (RBAC)       │
│  onboarding.py        신규 합류자 Q&A (RAG 기반)              │
│  feedback_loop.py     월간 보고서 + 기술 부채 분석             │
│  project_registry.py  멀티 프로젝트 관리                       │
│  project_context.py   프로젝트별 서비스 격리                   │
│                                                               │
│  dashboard/           Next.js 프론트엔드                       │
│    src/app/            7개 라우트 페이지                       │
│    src/components/     공통 컴포넌트                           │
│    src/lib/            API 클라이언트 + 유틸리티               │
│                                                               │
└───────────────────────────────────────────────────────────────┘
```

### 건강도 점수 (4축)

```
┌─────────────────────────────────────────────────────┐
│                                                     │
│   건강도 점수 = 가중 평균 (0~100)                    │
│                                                     │
│   ┌─────────────────────────────┐                   │
│   │  Gate 통과율         × 40%  │  ← 6-Gate 결과   │
│   ├─────────────────────────────┤                   │
│   │  아키텍처 일관성     × 25%  │  ← ADR 준수율    │
│   ├─────────────────────────────┤                   │
│   │  코드 품질 점수      × 20%  │  ← 보안/성능     │
│   ├─────────────────────────────┤                   │
│   │  활동 지수           × 15%  │  ← 테스트 실행   │
│   └─────────────────────────────┘                   │
│                                                     │
│   90~100: 우수    70~89: 양호                       │
│   50~69:  주의    0~49:  위험 (기술 부채)           │
│                                                     │
└─────────────────────────────────────────────────────┘
```

### 알림 시스템

```
조건                              레벨        알림
────────────────────────────────  ─────────── ──────────
Gate 실패율 > 50%                 CRITICAL    즉시 알림
Gate 실패율 > 30%                 WARNING     경고
AI 비용 > $20/월                  CRITICAL    즉시 알림
AI 비용 > $5/월                   WARNING     경고
건강도 < 30                       CRITICAL    즉시 알림
건강도 < 60                       WARNING     경고
아키텍처 위반 3건 이상            WARNING     경고
작업 영역 충돌 감지               WARNING     경고
```

### 주요 API 엔드포인트

```
인증 API:
  POST /api/auth/login           로그인
  POST /api/auth/register        회원가입 (관리자만)
  GET  /api/auth/verify          토큰 검증

RAG API (Layer 2):
  POST /api/rag/search           시맨틱 코드 검색
  POST /api/rag/index            코드베이스 인덱싱

파이프라인 API (Layer 3):
  POST /api/pipeline             6-Gate 파이프라인 실행
  GET  /api/gate/history         Gate 실행 이력

협업 API (Layer 4):
  POST /api/zone/declare         작업 영역 선언
  POST /api/zone/release         작업 영역 해제
  GET  /api/zone/active          활성 영역 조회
  POST /api/decision/extract     설계 결정 추출

대시보드 API (Layer 5):
  GET  /api/dashboard            종합 개요
  GET  /api/health               건강도 점수
  GET  /api/alerts               알림 목록
  POST /api/onboarding/qa        온보딩 Q&A

WebSocket:
  WS  /ws                        실시간 업데이트 (Gate 결과, 영역 변경, 알림)

멀티 프로젝트 API:
  GET    /api/projects           프로젝트 목록
  POST   /api/projects           프로젝트 등록
  GET    /api/projects/{id}      프로젝트 상세
  DELETE /api/projects/{id}      프로젝트 삭제
```

---

## 전체 데이터 흐름: 코드 커밋 시나리오

```
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  [개발자]                                                        │
│     │                                                            │
│     │  1. PACT-D 템플릿으로 AI에게 요청 (Layer 1)                │
│     │                                                            │
│     ▼                                                            │
│  [Cursor IDE]                                                    │
│     │                                                            │
│     │  2. AI가 코드 생성                                         │
│     │                                                            │
│     ▼                                                            │
│  [파일 저장]                                                     │
│     │                                                            │
│     ├──────────────────────────────────────────────┐             │
│     │                                              │             │
│     ▼                                              ▼             │
│  [Git Pre-commit Hook]                    [FileWatcher] (L4)     │
│     │                                              │             │
│     │  3. Gate 1-2 자동 실행 (L2)                   │  자동 작업  │
│     │     문법 오류 → 커밋 차단                      │  영역 등록  │
│     │     규칙 위반 → 커밋 차단                      │             │
│     │                                              ▼             │
│     ▼                                     [충돌 감지] (L4)       │
│  [git commit 성공]                          다른 팀원과           │
│     │                                       파일 겹침 확인       │
│     │  4. 전체 파이프라인 실행                       │             │
│     │                                              ▼             │
│     ▼                                     [대시보드 알림] (L5)   │
│  [GateChainRunner] (L3)                                          │
│     │                                                            │
│     ├─ Gate 3: 테스트 영향 분석                                   │
│     ├─ Gate 4: 보안/성능 검사                                     │
│     ├─ Gate 5: 아키텍처 검증                                      │
│     └─ Gate 6: 충돌 감지                                          │
│     │                                                            │
│     ▼                                                            │
│  [PipelineResult]                                                │
│     │                                                            │
│     │  5. 결과 전파                                               │
│     │                                                            │
│     ├──▶ [McpServer] (L4) ──▶ MCP 브로드캐스트                   │
│     ├──▶ [MetricsCollector] (L5) ──▶ 건강도 점수 갱신            │
│     ├──▶ [AlertSystem] (L5) ──▶ 임계값 초과시 알림               │
│     └──▶ [WebSocket] (L5) ──▶ 대시보드 실시간 업데이트           │
│                                                                  │
│     │  6. 코드 인덱싱 (L2)                                       │
│     │                                                            │
│     ▼                                                            │
│  [CodebaseIndexer]                                               │
│     변경 파일 → 청크 분할 → ChromaDB 갱신                        │
│     → 즉시 검색 가능                                              │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---

## 전체 데이터 흐름: 코드 검색 시나리오

```
[Cursor 또는 대시보드에서 검색]
  "로그인 인증 함수"
         │
         ▼
┌────────────────┐     ┌────────────────┐     ┌────────────────┐
│  CodeSearcher  │────▶│  ChromaDB      │────▶│  결과 반환     │
│  (Layer 2)     │     │                │     │                │
│  자연어 쿼리    │     │  벡터 유사도    │     │  파일 경로     │
│  top_k=10      │     │  cosine 검색   │     │  코드 내용     │
│                │     │                │     │  관련도 점수    │
└────────────────┘     └────────────────┘     └────────────────┘
                                                      │
                                                      ▼
                                              [IDE에서 파일 열기]
                                              또는
                                              [대시보드에서 표시]
```

---

## 전체 데이터 흐름: 팀 협업 시나리오

```
┌────────────────────────────────────────────────────────────────┐
│                                                                │
│  [팀장 PC]                        [팀원 PC]                    │
│                                                                │
│  vibe-x server                    vibe-x watch                 │
│  --host 0.0.0.0                   --author 팀원이름            │
│       │                           --server http://팀장:8000    │
│       │                                │                       │
│       ▼                                ▼                       │
│  ┌──────────┐                    ┌──────────────┐             │
│  │ FastAPI  │◀───── HTTP ───────│ FileWatcher  │             │
│  │ :8000    │                    │              │             │
│  │          │────── WS ────────▶│ 실시간 알림   │             │
│  └──────────┘                    └──────────────┘             │
│       │                                                        │
│       ▼                                                        │
│  ┌──────────────────────────────┐                             │
│  │  대시보드 (브라우저)          │                             │
│  │                              │                             │
│  │  팀원 A: src/auth.py 작업 중  │                             │
│  │  팀원 B: src/api.py 작업 중   │                             │
│  │                              │                             │
│  │  [경고] A ↔ B: utils.py 충돌  │                             │
│  └──────────────────────────────┘                             │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

---

## 배포 아키텍처

### pip 배포 (개발자 PC)

```
pip install vibe-x
       │
       ▼
┌─────────────────────────────────────────────┐
│  vibe_x 패키지 (하나의 pip 패키지)            │
│                                             │
│  vibe-x server    → FastAPI + 정적 대시보드  │
│  vibe-x mcp       → Cursor MCP 서버 (stdio) │
│  vibe-x watch     → 파일 변경 감시기         │
│  vibe-x gate      → Gate 1-2 실행           │
│  vibe-x pipeline  → 6-Gate 전체 실행        │
│  vibe-x search    → 시맨틱 코드 검색        │
│  vibe-x index     → 코드베이스 인덱싱       │
│                                             │
│  Node.js 불필요 (정적 HTML 내장)             │
└─────────────────────────────────────────────┘
```

### Docker 배포 (공유 서버)

```
docker compose up -d
       │
       ▼
┌──────────────────────────────────────────────────────┐
│                                                      │
│  ┌──────────────────┐     ┌──────────────────┐      │
│  │  프론트엔드       │     │  백엔드           │      │
│  │  Node.js 22      │     │  Python 3.11     │      │
│  │  Next.js         │     │  FastAPI         │      │
│  │  :3000           │────▶│  :8000           │      │
│  │                  │     │  ChromaDB        │      │
│  │  프록시:          │     │  sentence-       │      │
│  │  /api → :8000    │     │  transformers    │      │
│  └──────────────────┘     └──────────────────┘      │
│                                                      │
│  또는 통합 이미지 (Dockerfile):                       │
│  ┌──────────────────────────────────────────┐       │
│  │  Python + 정적 대시보드                    │       │
│  │  :8000 (API + HTML 모두 서빙)             │       │
│  └──────────────────────────────────────────┘       │
│                                                      │
└──────────────────────────────────────────────────────┘
```

### MCP 등록 (Cursor)

```
Cursor Settings > MCP > Add
       │
       ▼
┌──────────────────────────────────────────────────┐
│                                                  │
│  pip 설치 후:                                     │
│  { "command": "vibe-x", "args": ["mcp"] }        │
│                                                  │
│  또는 소스 직접 사용:                              │
│  { "command": "python",                          │
│    "args": ["mcp/mcp_server.py"],                │
│    "cwd": "/프로젝트/경로" }                      │
│                                                  │
│  결과: Cursor에 21개 도구 추가                    │
│                                                  │
└──────────────────────────────────────────────────┘
```

---

## 파일 구조 참조표

### Layer 1 — 문서

| 파일 | 목적 |
|------|------|
| `templates/pact-d.md` | PACT-D 프롬프트 프레임워크 |
| `coding-rules.md` | 팀 코딩 표준 (50개 규칙) |
| `project-definition.md` | 프로젝트 정의서 |
| `architecture-map.md` | 5-Layer 아키텍처 명세 |
| `docs/adr/*.md` | 아키텍처 결정 기록 |
| `memory.md` | AI 세션 컨텍스트 로그 |

### Layer 2 — RAG 엔진

| 파일 | 클래스 | 핵심 메서드 |
|------|--------|-------------|
| `vector_db.py` | `VectorStore` | add_chunks, search, delete_by_file |
| `chunker.py` | `CodeChunker` | chunk_file, _chunk_by_structure |
| `indexer.py` | `CodebaseIndexer` | index_project, index_file |
| `searcher.py` | `CodeSearcher` | search, search_similar_code |
| `meta_generator.py` | `MetaGenerator` | generate, batch_analyze |
| `gate_basic.py` | `BasicGate` | run_all (Gate 1-2) |

### Layer 3 — 품질 Gate

| 파일 | 클래스 | Gate 번호 |
|------|--------|-----------|
| `gate_runner.py` | `GateChainRunner` | 오케스트레이터 |
| `integration_agent.py` | `IntegrationAgent` | Gate 3 |
| `review_agent.py` | `ReviewAgent` | Gate 4 |
| `arch_agent.py` | `ArchitectureAgent` | Gate 5 |
| `collision_agent.py` | `CollisionAgent` | Gate 6 |

### Layer 4 — 협업

| 파일 | 클래스 | 역할 |
|------|--------|------|
| `mcp_server.py` | `McpServer` | 이벤트 버스 (Pub/Sub) |
| `work_zone.py` | `WorkZoneManager` | 작업 영역 + 충돌 감지 |
| `decision_extractor.py` | `DecisionExtractor` | 설계 결정 → ADR |
| `file_watcher.py` | `FileWatcher` | 실시간 파일 감시 |

### Layer 5 — 대시보드

| 파일 | 클래스 | 역할 |
|------|--------|------|
| `app.py` | FastAPI app | 50+ REST/WS 엔드포인트 |
| `metrics.py` | `MetricsCollector` | 건강도/비용/활동 추적 |
| `alert_system.py` | `AlertSystem` | 임계값 알림 |
| `auth.py` | `AuthManager` | 인증 + RBAC |
| `onboarding.py` | `OnboardingBriefing` | 신규 합류자 Q&A |
| `feedback_loop.py` | `FeedbackLoop` | 월간 보고서 |
| `project_registry.py` | `ProjectRegistry` | 멀티 프로젝트 관리 |
| `project_context.py` | `ProjectContextManager` | 프로젝트별 격리 |

### 공통 모듈

| 파일 | 역할 |
|------|------|
| `shared/config.py` | 설정 관리 (PathConfig, RagConfig, GateConfig) |
| `shared/types.py` | 공통 타입 (CodeChunk, GateResult, SearchResult 등) |
| `shared/logger.py` | 통합 로깅 |
| `shared/e2e_verifier.py` | E2E 테스트 헬퍼 |

---

## 상태 저장소

```
.chromadb/           벡터 DB (ChromaDB 영구 저장)
.meta/               코드 의도 메타데이터 (.meta.json)
.state/
  ├─ metrics.json    일별 메트릭, Gate 실행 이력
  ├─ work_zones.json 활성 작업 영역
  ├─ alerts.json     알림 상태 (해제 여부 포함)
  └─ projects.json   멀티 프로젝트 레지스트리
```

---

## CLI 명령어 전체 목록

```bash
# Layer 2: RAG
vibe-x index [경로]                     코드베이스 인덱싱
vibe-x search "검색어"                   시맨틱 코드 검색
vibe-x meta <파일>                       .meta.json 생성
vibe-x stats                             벡터 DB 통계
vibe-x reset                             벡터 DB 초기화

# Layer 3: Quality Gate
vibe-x gate <파일>                       Gate 1-2 실행
vibe-x pipeline <파일>                   Gate 1-6 전체 실행
vibe-x review <파일>                     Gate 4 (보안/성능)
vibe-x arch <파일>                       Gate 5 (아키텍처)

# Layer 4: Collaboration
vibe-x zone declare --files a.py b.py    작업 영역 선언
vibe-x zone release --author 이름        작업 영역 해제
vibe-x zone list                         활성 영역 조회
vibe-x watch --author 이름               파일 변경 자동 감시
vibe-x decision "회의록 텍스트"           설계 결정 추출

# Layer 5: Dashboard
vibe-x server --port 8000               대시보드 서버 시작
vibe-x onboarding                        온보딩 브리핑
vibe-x report                            월간 보고서

# MCP
vibe-x mcp                              Cursor MCP 서버 시작
```
