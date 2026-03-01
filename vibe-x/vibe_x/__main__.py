"""VIBE-X 통합 CLI 엔트리포인트.

pip install vibe-x 후 사용:
    vibe-x server              - 대시보드 서버 시작
    vibe-x mcp                 - Cursor용 MCP 서버 시작
    vibe-x watch --author 이름  - 파일 변경 감시 시작
    vibe-x gate <파일>          - 품질 게이트 실행
    vibe-x pipeline <파일>      - 6-Gate 파이프라인 실행
    vibe-x search <질의>        - 시맨틱 코드 검색
    vibe-x index [경로]         - 코드베이스 인덱싱
    vibe-x review <파일>        - 보안/성능 리뷰
    vibe-x arch <파일>          - 아키텍처 검증
    vibe-x zone <명령>          - 작업 영역 관리
    vibe-x decision <텍스트>    - 설계 결정 추출
    vibe-x meta <파일>          - 메타데이터 생성
    vibe-x onboarding           - 온보딩 브리핑
    vibe-x report               - 월별 리포트
    vibe-x stats                - DB 통계
    vibe-x reset                - DB 초기화
"""

import io
import os
import sys
from pathlib import Path

# Windows 콘솔 UTF-8 강제
if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    except Exception:
        pass

# 패키지 디렉토리를 sys.path에 추가하여 from src.xxx import ... 가 동작하도록 함
_PKG_DIR = Path(__file__).parent
sys.path.insert(0, str(_PKG_DIR))
os.environ["VIBE_X_NO_WRAP_STDOUT"] = "1"

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()


def _get_config():
    """프로젝트 루트 기반 설정을 로드한다."""
    from src.shared.config import load_config

    # pip 설치 시: _PKG_DIR 이 프로젝트 루트 역할
    # 개발 시: 현재 디렉토리 또는 환경변수로 지정
    project_root = os.environ.get("VIBE_X_PROJECT_ROOT")
    if project_root:
        return load_config(project_root=Path(project_root))
    return load_config(project_root=Path.cwd())


@click.group()
@click.version_option(version="1.0.0", prog_name="VIBE-X")
def main() -> None:
    """VIBE-X - AI Team Intelligence & Collaboration Platform"""
    pass


# ================================================================
# server: 대시보드 서버 시작
# ================================================================
@main.command()
@click.option("--port", default=8000, help="서버 포트")
@click.option("--host", default="127.0.0.1", help="서버 호스트 (팀 공유: 0.0.0.0)")
@click.option("--reload", is_flag=True, help="자동 리로드 (개발용)")
def server(port: int, host: str, reload: bool) -> None:
    """대시보드 서버를 시작한다."""
    import uvicorn

    console.print(Panel(
        f"[bold cyan]VIBE-X Dashboard Server[/bold cyan]\n"
        f"  http://{host}:{port}\n"
        f"  Press Ctrl+C to stop",
        border_style="cyan",
    ))

    uvicorn.run(
        "src.layer5_dashboard.app:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info",
    )


# ================================================================
# mcp: Cursor용 MCP 서버 시작
# ================================================================
@main.command()
@click.option("--project-root", default=".", help="프로젝트 루트 디렉토리")
@click.option("--transport", type=click.Choice(["stdio", "sse"]), default="stdio",
              help="전송 방식 (기본: stdio)")
def mcp(project_root: str, transport: str) -> None:
    """Cursor/Claude용 MCP 서버를 시작한다."""
    from src.shared.config import load_config

    root = Path(project_root).resolve()
    os.environ["VIBE_X_PROJECT_ROOT"] = str(root)

    config = load_config(project_root=root)

    from mcp_server import create_mcp_server
    mcp_srv = create_mcp_server(config, root)
    mcp_srv.run(transport=transport)


# ================================================================
# watch: 파일 변경 감시
# ================================================================
@main.command()
@click.option("--author", required=True, help="작업자 이름 (필수)")
@click.option("--server", "server_url", default="http://localhost:8000", help="VIBE-X 서버 URL")
@click.option("--path", "watch_path", default=".", help="감시할 디렉토리")
@click.option("--debounce", default=3.0, type=float, help="디바운스 시간 (초)")
@click.option("--auto-release", default=10, type=int, help="자동 해제 시간 (분, 0=비활성)")
def watch(author: str, server_url: str, watch_path: str, debounce: float, auto_release: int) -> None:
    """파일 변경을 자동 감지하여 서버에 작업 영역을 등록한다."""
    from src.layer4_collab.file_watcher import FileWatcher

    config = _get_config()
    target = Path(watch_path).resolve()

    console.print(Panel(
        f"[bold cyan]작업자:[/bold cyan] {author}\n"
        f"[bold cyan]감시 경로:[/bold cyan] {target}\n"
        f"[bold cyan]서버:[/bold cyan] {server_url}\n"
        f"[bold cyan]디바운스:[/bold cyan] {debounce}초\n"
        f"[bold cyan]자동 해제:[/bold cyan] {auto_release}분"
        + (" (비활성)" if auto_release == 0 else ""),
        title="VIBE-X File Watcher",
        border_style="cyan",
    ))

    console.print("[green]파일 감시 시작... (Ctrl+C로 중지)[/green]\n")

    watcher = FileWatcher(
        author=author,
        server_url=server_url,
        watch_path=str(target),
        debounce_seconds=debounce,
        auto_release_minutes=auto_release,
        config=config,
    )
    watcher.start()
    console.print("\n[yellow]파일 워처가 중지되었습니다.[/yellow]")


# ================================================================
# index: 코드베이스 인덱싱
# ================================================================
@main.command()
@click.argument("path", default=".", type=click.Path(exists=True))
def index(path: str) -> None:
    """코드베이스를 벡터 DB에 인덱싱한다."""
    from src.layer2_rag.indexer import CodebaseIndexer

    config = _get_config()
    indexer = CodebaseIndexer(config)
    target = Path(path).resolve()

    console.print(Panel(f"[bold cyan]인덱싱 대상:[/bold cyan] {target}", title="VIBE-X Indexer", border_style="cyan"))

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("인덱싱 중...", total=None)
        stats = indexer.index_project(target)
        progress.update(task, description="완료!")

    table = Table(title="인덱싱 결과", border_style="green")
    table.add_column("항목", style="bold")
    table.add_column("값", justify="right")
    table.add_row("전체 파일", str(stats.total_files))
    table.add_row("인덱싱 완료", f"[green]{stats.indexed_files}[/green]")
    table.add_row("스킵", str(stats.skipped_files))
    table.add_row("에러", f"[red]{len(stats.errors)}[/red]" if stats.errors else "0")
    table.add_row("총 청크", f"[cyan]{stats.total_chunks}[/cyan]")
    table.add_row("소요 시간", f"{stats.duration_seconds}s")
    console.print(table)


# ================================================================
# search: 시맨틱 코드 검색
# ================================================================
@main.command()
@click.argument("query")
@click.option("-k", "--top-k", default=5, help="반환할 결과 수")
def search(query: str, top_k: int) -> None:
    """자연어로 코드베이스를 검색한다."""
    from src.layer2_rag.searcher import CodeSearcher

    config = _get_config()
    searcher = CodeSearcher(config)

    console.print(Panel(f"[bold cyan]질의:[/bold cyan] {query}", title="VIBE-X Search", border_style="cyan"))

    results = searcher.search(query, top_k)
    if not results:
        console.print("[yellow]검색 결과가 없습니다. 먼저 인덱싱을 실행하세요.[/yellow]")
        return

    for i, r in enumerate(results, 1):
        score_pct = f"{r.relevance_score:.0%}"
        color = "green" if r.relevance_score > 0.7 else "yellow" if r.relevance_score > 0.4 else "red"
        name = f" ({r.metadata.get('name', '')})" if r.metadata.get("name") else ""
        console.print(Panel(
            r.content[:500] + ("..." if len(r.content) > 500 else ""),
            title=f"[{color}][{i}] {score_pct}[/{color}] - {r.file_path}:{r.start_line}-{r.end_line}{name}",
            border_style=color,
        ))


# ================================================================
# gate: 품질 게이트 (Gate 1-2)
# ================================================================
@main.command()
@click.argument("file_path", type=click.Path(exists=True))
def gate(file_path: str) -> None:
    """파일에 대해 품질 게이트(Gate 1-2)를 실행한다."""
    from src.layer2_rag.gate_basic import BasicGate
    from src.shared.types import GateStatus

    config = _get_config()
    runner = BasicGate(config)
    results = runner.run_all(Path(file_path))

    for r in results:
        _display_gate_result(r)


# ================================================================
# pipeline: 6-Gate 전체 파이프라인
# ================================================================
@main.command()
@click.argument("file_path", type=click.Path(exists=True))
@click.option("--author", default="current", help="작업자 식별자")
def pipeline(file_path: str, author: str) -> None:
    """6-Gate 전체 파이프라인을 실행한다."""
    from src.layer3_agents.gate_runner import GateChainRunner
    from src.shared.types import GateStatus

    config = _get_config()
    runner = GateChainRunner(config)
    result = runner.run_all(Path(file_path), author=author)

    table = Table(title="Gate 파이프라인 결과", border_style="cyan")
    table.add_column("Gate", style="bold", width=8)
    table.add_column("이름", width=22)
    table.add_column("상태", width=8)
    table.add_column("메시지")

    for gr in result.gate_results:
        if gr.status == GateStatus.PASSED:
            s = "[green]PASS[/green]"
        elif gr.status == GateStatus.WARNING:
            s = "[yellow]WARN[/yellow]"
        elif gr.status == GateStatus.FAILED:
            s = "[red]FAIL[/red]"
        else:
            s = "[dim]SKIP[/dim]"
        table.add_row(str(gr.gate_number), gr.gate_name, s, gr.message)

    console.print(table)
    console.print(f"\n[bold]종합:[/bold] {result.overall_status.value} — {result.summary}")


# ================================================================
# review: Gate 4 보안/성능 리뷰
# ================================================================
@main.command()
@click.argument("file_path", type=click.Path(exists=True))
def review(file_path: str) -> None:
    """Gate 4: 보안/성능 코드 리뷰를 실행한다."""
    from src.layer3_agents.review_agent import ReviewAgent

    config = _get_config()
    agent = ReviewAgent(config)
    result = agent.run(Path(file_path))
    _display_gate_result(result)


# ================================================================
# arch: Gate 5 아키텍처 검증
# ================================================================
@main.command()
@click.argument("file_path", type=click.Path(exists=True))
def arch(file_path: str) -> None:
    """Gate 5: 아키텍처 정합성을 검증한다."""
    from src.layer3_agents.arch_agent import ArchitectureAgent

    config = _get_config()
    agent = ArchitectureAgent(config)
    result = agent.run(Path(file_path))
    _display_gate_result(result)


# ================================================================
# zone: 작업 영역 관리
# ================================================================
@main.command()
@click.argument("action", type=click.Choice(["declare", "release", "list", "map"]))
@click.option("--author", default="current", help="작업자 식별자")
@click.option("--files", "-f", multiple=True, help="수정 예정 파일 경로")
@click.option("--desc", default="", help="작업 설명")
def zone(action: str, author: str, files: tuple, desc: str) -> None:
    """작업 영역 관리 (declare/release/list/map)."""
    from src.layer4_collab.work_zone import WorkZoneManager

    config = _get_config()
    manager = WorkZoneManager(config=config)

    if action == "declare":
        if not files:
            console.print("[red]--files 옵션으로 수정 예정 파일을 지정하세요.[/red]")
            return
        result = manager.declare(author, list(files), desc)
        console.print(f"[green]작업 영역 선언:[/green] {result['file_count']}개 파일")
        if result["conflicts"]:
            for c in result["conflicts"]:
                console.print(f"  [yellow]충돌:[/yellow] {c['conflicting_author']} - {len(c['overlapping_files'])}개 파일")
    elif action == "release":
        ok = manager.release(author)
        console.print(f"[green]'{author}' 해제 완료[/green]" if ok else f"[yellow]'{author}' - 활성 영역 없음[/yellow]")
    elif action == "list":
        zones = manager.get_active_zones()
        if not zones:
            console.print("[dim]활성 작업 영역 없음[/dim]")
        else:
            table = Table(title="활성 작업 영역", border_style="cyan")
            table.add_column("작업자", style="bold")
            table.add_column("파일 수")
            table.add_column("설명")
            for name, z in zones.items():
                table.add_row(name, str(len(z.files)), z.description)
            console.print(table)
    elif action == "map":
        file_map = manager.get_zone_map()
        if not file_map:
            console.print("[dim]활성 매핑 없음[/dim]")
        else:
            table = Table(title="파일-작업자 매핑", border_style="cyan")
            table.add_column("파일")
            table.add_column("작업자")
            for fp, authors in sorted(file_map.items()):
                table.add_row(fp, ", ".join(authors))
            console.print(table)


# ================================================================
# decision: 설계 결정 추출
# ================================================================
@main.command()
@click.argument("text_or_file")
def decision(text_or_file: str) -> None:
    """텍스트 또는 파일에서 설계 결정을 추출한다."""
    from src.layer4_collab.decision_extractor import DecisionExtractor

    config = _get_config()
    extractor = DecisionExtractor(config)

    path = Path(text_or_file)
    if path.exists():
        text = path.read_text(encoding="utf-8", errors="replace")
    else:
        text = text_or_file

    decisions = extractor.extract_from_text(text, source="cli")
    if not decisions:
        console.print("[yellow]설계 결정이 감지되지 않았습니다.[/yellow]")
        return

    for d in decisions:
        console.print(Panel(
            f"[bold]{d.title}[/bold]\n신뢰도: {d.confidence:.0%}\n결정: {d.decision[:200]}",
            title=f"Decision (출처: {d.source})",
            border_style="magenta",
        ))
        if d.confidence >= 0.5:
            adr_path = extractor.save_as_adr(d)
            if adr_path:
                console.print(f"  [green]ADR 저장:[/green] {adr_path}")


# ================================================================
# meta: 메타데이터 생성
# ================================================================
@main.command()
@click.argument("file_path", type=click.Path(exists=True))
def meta(file_path: str) -> None:
    """파일의 .meta.json을 자동 생성한다."""
    from src.layer2_rag.meta_generator import MetaGenerator

    config = _get_config()
    gen = MetaGenerator(config)
    result = gen.analyze_and_generate(Path(file_path))

    if result:
        console.print(f"[green]메타 파일 생성 완료:[/green] {result}")
    else:
        console.print("[yellow]분석 실패 또는 지원하지 않는 파일 형식[/yellow]")


# ================================================================
# onboarding: 온보딩 브리핑
# ================================================================
@main.command()
def onboarding() -> None:
    """온보딩 브리핑을 생성하여 표시한다."""
    from src.layer5_dashboard.onboarding import OnboardingBriefing

    config = _get_config()
    briefing = OnboardingBriefing(config)
    data = briefing.generate_briefing()

    ov = data.get("project_overview", {})
    console.print(Panel(
        f"[bold]{ov.get('title', 'VIBE-X')}[/bold]\n{ov.get('description', '')}",
        title="Project Overview",
        border_style="cyan",
    ))


# ================================================================
# report: 월별 리포트
# ================================================================
@main.command()
def report() -> None:
    """월별 자동 리포트를 생성한다."""
    from src.layer5_dashboard.feedback_loop import FeedbackLoop

    config = _get_config()
    fb = FeedbackLoop(config)
    data = fb.generate_monthly_report()

    summary = data.get("summary", {})
    table = Table(title=f"Monthly Report - {data.get('month', '')}", border_style="cyan")
    table.add_column("Metric", style="bold")
    table.add_column("Value", justify="right")
    table.add_row("Gate Runs", str(summary.get("total_gate_runs", 0)))
    table.add_row("Pass Rate", f"{summary.get('pass_rate', 0)}%")
    table.add_row("AI Cost", f"${summary.get('total_cost_usd', 0)}")
    console.print(table)


# ================================================================
# stats: DB 통계
# ================================================================
@main.command()
def stats() -> None:
    """벡터 DB 통계를 조회한다."""
    from src.layer2_rag.vector_db import VectorStore

    config = _get_config()
    store = VectorStore(config)
    db_stats = store.get_stats()

    table = Table(title="VIBE-X Vector DB 통계", border_style="cyan")
    table.add_column("항목", style="bold")
    table.add_column("값", justify="right")
    table.add_row("컬렉션", db_stats["collection_name"])
    table.add_row("총 청크 수", f"[cyan]{db_stats['total_chunks']}[/cyan]")
    table.add_row("DB 경로", db_stats["db_path"])
    console.print(table)


# ================================================================
# reset: DB 초기화
# ================================================================
@main.command()
@click.confirmation_option(prompt="정말로 모든 데이터를 삭제하시겠습니까?")
def reset() -> None:
    """벡터 DB를 초기화한다 (모든 데이터 삭제)."""
    from src.layer2_rag.vector_db import VectorStore

    config = _get_config()
    store = VectorStore(config)
    store.reset()
    console.print("[red]벡터 DB가 초기화되었습니다.[/red]")


# ================================================================
# Helper
# ================================================================
def _display_gate_result(result) -> None:
    """단일 Gate 결과를 화면에 표시한다."""
    from src.shared.types import GateStatus

    if result.status == GateStatus.PASSED:
        icon, color = "PASS", "green"
    elif result.status == GateStatus.WARNING:
        icon, color = "WARN", "yellow"
    elif result.status == GateStatus.FAILED:
        icon, color = "FAIL", "red"
    else:
        icon, color = "SKIP", "dim"

    console.print(f"\n[{color}][{icon}] Gate {result.gate_number}: {result.gate_name}[/{color}]")
    console.print(f"  {result.message}")
    for detail in result.details[:10]:
        console.print(f"  [dim]- {detail}[/dim]")
    if len(result.details) > 10:
        console.print(f"  [dim]... 외 {len(result.details) - 10}개[/dim]")


if __name__ == "__main__":
    main()
