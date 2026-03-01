# VIBE-X

AI Team Intelligence & Collaboration Platform for Vibe Coding.

바이브코딩에서 AI가 생성하는 코드의 품질을 자동으로 관리하고, 팀원 간 충돌을 실시간으로 감지하는 플랫폼.

## 설치 방법 3가지

### 1. MCP (Cursor 연동)

Cursor Settings > MCP > Add 에서:

```json
{
  "mcpServers": {
    "vibe-x": {
      "command": "python",
      "args": ["mcp/mcp_server.py"],
      "cwd": "/프로젝트/경로"
    }
  }
}
```

또는 pip 설치 후:

```json
{
  "mcpServers": {
    "vibe-x": {
      "command": "vibe-x",
      "args": ["mcp"]
    }
  }
}
```

21개 도구가 Cursor에 추가됩니다: 품질 검사, 코드 검색, 보안 리뷰, 팀 협업 등.

### 2. pip

```bash
pip install vibe-x
```

사용:

```bash
vibe-x server                    # 대시보드 서버 시작
vibe-x mcp                      # Cursor MCP 서버 시작
vibe-x watch --author 이름       # 파일 변경 자동 감지
vibe-x gate file.py             # 품질 게이트 실행
vibe-x pipeline file.py         # 6-Gate 전체 파이프라인
vibe-x search "로그인 함수"      # 시맨틱 코드 검색
```

### 3. Docker

```bash
docker build -t vibe-x .
docker run -d -p 8000:8000 --name vibe-x-server vibe-x
```

http://localhost:8000 에서 대시보드 접속.

또는 docker-compose (백엔드 + 프론트엔드 분리):

```bash
cd vibe-x
docker compose up -d
```

## 팀 협업 (원격)

```
팀장:
  docker run -d -p 8000:8000 vibe-x    # 서버 시작
  ngrok http 8000                       # 터널 열기

팀원:
  pip install vibe-x
  vibe-x watch --author 이름 --server https://xxxx.ngrok-free.app
```

AI가 파일을 수정하면 자동으로 감지 → 같은 파일을 다른 팀원이 수정 중이면 실시간 경고.

## 아키텍처

```
Layer 1  Structured Prompts (PACT-D)     — templates/
Layer 2  RAG Memory Engine               — src/layer2_rag/
Layer 3  Multi-Agent Quality Gate (6개)   — src/layer3_agents/
Layer 4  Collaboration Orchestrator       — src/layer4_collab/
Layer 5  Team Intelligence Dashboard      — src/layer5_dashboard/
```

## 6-Gate Pipeline

```
Gate 1  문법 검사         — 구문 오류, 인코딩
Gate 2  코딩 규칙         — coding-rules.md 기반
Gate 3  통합 테스트       — 영향 범위 분석 + 관련 테스트 실행
Gate 4  보안/성능 리뷰    — OWASP 패턴, 성능 안티패턴
Gate 5  아키텍처 검증     — Layer 의존성, 네이밍
Gate 6  충돌 감지         — 팀원 간 파일 충돌
```

## License

MIT
