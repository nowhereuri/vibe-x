"""VIBE-X MCP 서버 팩토리.

pip 패키지에서 `vibe-x mcp` 명령으로 MCP 서버를 생성할 때 사용한다.
기존 mcp/mcp_server.py 의 로직을 재사용하되, 패키지 내부에서 동작하도록 경로를 조정한다.
"""

import json
import threading
from pathlib import Path
from urllib import request as urllib_request

from mcp.server.fastmcp import FastMCP

from src.shared.config import VibeXConfig
from src.shared.types import GateStatus


# 대시보드 연동 URL
DASHBOARD_API = "http://127.0.0.1:8000"


def _send_to_dashboard(gate_number: int, gate_name: str, status: str,
                       message: str, details: list, file_path: str = "") -> None:
    """Gate 결과를 대시보드 API에 비동기로 전송한다."""
    def _post():
        try:
            payload = json.dumps({
                "gate_number": gate_number,
                "gate_name": gate_name,
                "status": status,
                "message": message,
                "details": details[:20],
                "file_path": file_path,
            }).encode("utf-8")
            req = urllib_request.Request(
                f"{DASHBOARD_API}/api/gate-result",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            urllib_request.urlopen(req, timeout=3)
        except Exception:
            pass
    threading.Thread(target=_post, daemon=True).start()


def create_mcp_server(config: VibeXConfig, project_root: Path) -> FastMCP:
    """VIBE-X MCP 서버를 생성한다."""

    mcp = FastMCP(
        name="VIBE-X",
        instructions=(
            "VIBE-X AI 코드 품질 및 팀 협업 MCP 서버. "
            "6-Gate 품질 파이프라인, 시맨틱 검색, 보안 리뷰, "
            "팀 협업(Work Zone), 메타 분석을 제공합니다."
        ),
    )

    @mcp.tool()
    def gate_check(file_path: str) -> str:
        """파일에 대해 기본 품질 게이트(Gate 1-2)를 실행합니다."""
        from src.layer2_rag.gate_basic import BasicGate

        path = Path(file_path)
        if not path.exists():
            return json.dumps({"error": f"파일을 찾을 수 없습니다: {file_path}"}, ensure_ascii=False)

        gate = BasicGate(config)
        results = gate.run_all(path)

        output = []
        for r in results:
            output.append({
                "gate": r.gate_number, "name": r.gate_name,
                "status": r.status.value, "message": r.message, "issues": r.details[:10],
            })
            _send_to_dashboard(r.gate_number, r.gate_name, r.status.value, r.message, r.details, file_path)

        return json.dumps(output, ensure_ascii=False, indent=2)

    @mcp.tool()
    def pipeline(file_path: str, author: str = "ai-assistant") -> str:
        """6-Gate 전체 파이프라인을 실행합니다."""
        from src.layer3_agents.gate_runner import GateChainRunner

        path = Path(file_path)
        if not path.exists():
            return json.dumps({"error": f"파일을 찾을 수 없습니다: {file_path}"}, ensure_ascii=False)

        runner = GateChainRunner(config)
        result = runner.run_all(path, author=author)

        gates = []
        for r in result.gate_results:
            gates.append({
                "gate": r.gate_number, "name": r.gate_name,
                "status": r.status.value, "message": r.message, "issues": r.details[:5],
            })
            _send_to_dashboard(r.gate_number, r.gate_name, r.status.value, r.message, r.details, file_path)

        return json.dumps({
            "overall": result.overall_status.value,
            "summary": result.summary,
            "gates": gates,
        }, ensure_ascii=False, indent=2)

    @mcp.tool()
    def security_review(file_path: str) -> str:
        """파일의 보안 취약점과 성능 안티패턴을 검사합니다."""
        from src.layer3_agents.review_agent import ReviewAgent

        path = Path(file_path)
        if not path.exists():
            return json.dumps({"error": f"파일을 찾을 수 없습니다: {file_path}"}, ensure_ascii=False)

        agent = ReviewAgent(config)
        r = agent.run(path)
        _send_to_dashboard(r.gate_number, r.gate_name, r.status.value, r.message, r.details, file_path)

        return json.dumps({"status": r.status.value, "message": r.message, "issues": r.details}, ensure_ascii=False, indent=2)

    @mcp.tool()
    def architecture_check(file_path: str) -> str:
        """파일의 아키텍처 규칙 준수를 검증합니다."""
        from src.layer3_agents.arch_agent import ArchitectureAgent

        path = Path(file_path)
        if not path.exists():
            return json.dumps({"error": f"파일을 찾을 수 없습니다: {file_path}"}, ensure_ascii=False)

        agent = ArchitectureAgent(config)
        r = agent.run(path)
        _send_to_dashboard(r.gate_number, r.gate_name, r.status.value, r.message, r.details, file_path)

        return json.dumps({"status": r.status.value, "message": r.message, "issues": r.details}, ensure_ascii=False, indent=2)

    @mcp.tool()
    def code_search(query: str, top_k: int = 5) -> str:
        """자연어로 코드베이스를 검색합니다."""
        from src.layer2_rag.searcher import CodeSearcher

        searcher = CodeSearcher(config)
        results = searcher.search(query, top_k=top_k)

        if not results:
            return json.dumps({"message": "검색 결과 없음. 먼저 index_codebase를 실행하세요."}, ensure_ascii=False)

        return json.dumps([{
            "file": r.file_path, "lines": f"{r.start_line}-{r.end_line}",
            "relevance": f"{r.relevance_score:.0%}", "content": r.content[:500],
        } for r in results], ensure_ascii=False, indent=2)

    @mcp.tool()
    def index_codebase(path: str = ".") -> str:
        """프로젝트 코드베이스를 벡터 DB에 인덱싱합니다."""
        from src.layer2_rag.indexer import CodebaseIndexer

        indexer = CodebaseIndexer(config)
        target = Path(path).resolve()
        stats = indexer.index_project(target)

        return json.dumps({
            "total_files": stats.total_files, "indexed": stats.indexed_files,
            "chunks": stats.total_chunks, "duration_seconds": round(stats.duration_seconds, 2),
        }, ensure_ascii=False, indent=2)

    @mcp.tool()
    def work_zone(action: str, author: str, files: str = "", description: str = "") -> str:
        """팀 작업 영역을 관리합니다. action: declare/release/list/map"""
        from src.layer4_collab.work_zone import WorkZoneManager

        manager = WorkZoneManager(config=config)

        if action == "declare":
            file_list = [f.strip() for f in files.split(",") if f.strip()]
            if not file_list:
                return json.dumps({"error": "files 파라미터가 필요합니다"}, ensure_ascii=False)
            return json.dumps(manager.declare(author, file_list, description), ensure_ascii=False, indent=2)
        elif action == "release":
            return json.dumps({"released": manager.release(author)}, ensure_ascii=False)
        elif action == "list":
            zones = manager.get_active_zones()
            return json.dumps({n: z.to_dict() for n, z in zones.items()}, ensure_ascii=False, indent=2)
        elif action == "map":
            return json.dumps(manager.get_zone_map(), ensure_ascii=False, indent=2)
        return json.dumps({"error": f"알 수 없는 action: {action}"}, ensure_ascii=False)

    @mcp.tool()
    def extract_decisions(text: str) -> str:
        """텍스트에서 설계 결정을 자동 추출합니다."""
        from src.layer4_collab.decision_extractor import DecisionExtractor

        extractor = DecisionExtractor(config)
        decisions = extractor.extract_from_text(text, source="mcp-tool")

        if not decisions:
            return json.dumps({"message": "설계 결정이 감지되지 않았습니다."}, ensure_ascii=False)

        output = []
        for d in decisions:
            entry = {"title": d.title, "decision": d.decision[:300], "confidence": f"{d.confidence:.0%}"}
            if d.confidence >= 0.5:
                adr_path = extractor.save_as_adr(d)
                if adr_path:
                    entry["adr_saved"] = str(adr_path)
            output.append(entry)

        return json.dumps(output, ensure_ascii=False, indent=2)

    @mcp.tool()
    def health_breakdown() -> str:
        """프로젝트 건강 점수를 상세 분해하여 반환합니다."""
        from src.layer5_dashboard.metrics import MetricsCollector

        metrics = MetricsCollector(config)
        return json.dumps(metrics.get_health_breakdown(), ensure_ascii=False, indent=2)

    return mcp
