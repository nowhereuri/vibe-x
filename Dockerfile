###############################################################################
# VIBE-X 통합 Docker 이미지
#
# FastAPI 백엔드 + 대시보드 정적 파일을 하나의 컨테이너로 제공
#
# 빌드:
#   docker build -t vibe-x .
#
# 실행:
#   docker run -p 8000:8000 vibe-x
#
# 팀 공유:
#   docker run -d -p 8000:8000 --name vibe-x-server vibe-x
###############################################################################

# --- Stage 1: 대시보드 정적 빌드 ---
FROM node:22-alpine AS dashboard-builder

WORKDIR /dashboard

COPY vibe-x/dashboard/package.json vibe-x/dashboard/package-lock.json* ./
RUN npm ci --ignore-scripts

COPY vibe-x/dashboard/ .

ENV BUILD_MODE=export
RUN npm run build


# --- Stage 2: Python 백엔드 ---
FROM python:3.11-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends build-essential && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /workspace/vibe-x

# Python 의존성
COPY vibe-x/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 소스 코드
COPY vibe-x/src/ src/
COPY vibe-x/docs/ docs/
COPY vibe-x/templates/ templates/
COPY vibe-x/memory.md memory.md

# 대시보드 정적 파일 (Stage 1에서 빌드됨)
COPY --from=dashboard-builder /dashboard/out/ dashboard/out/

# 데이터 디렉토리
RUN mkdir -p .meta .state .chromadb src/layer5_dashboard/static docs/adr

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/workspace/vibe-x

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/dashboard')" || exit 1

CMD ["uvicorn", "src.layer5_dashboard.app:app", "--host", "0.0.0.0", "--port", "8000"]
