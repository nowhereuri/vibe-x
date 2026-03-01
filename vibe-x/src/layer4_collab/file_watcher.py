"""바이브코딩 자동 충돌 감지 - 파일 워처.

파일 변경을 실시간으로 감지하여 VIBE-X 서버에 자동으로 작업 영역을 등록한다.
바이브코딩에서 AI가 어떤 파일을 수정할지 예측할 수 없으므로,
watchdog으로 파일 변경을 감지하고 서버에 자동 보고한다.

사용법:
    watcher = FileWatcher(
        author="alice",
        server_url="http://localhost:8000",
        watch_path="/path/to/project",
    )
    watcher.start()  # Ctrl+C로 중지
"""

import time
import threading
from datetime import datetime
from pathlib import Path

import httpx
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent

from src.shared.config import VibeXConfig, load_config
from src.shared.logger import get_logger

logger = get_logger("watcher")

# 기본 무시 디렉토리 (config에 추가로 .state, .cursor 등 포함)
_EXTRA_IGNORED = {".state", ".cursor", ".vscode", ".idea", "out", ".next"}


class ChangeBuffer:
    """빠른 연속 변경을 디바운스하여 모아서 전송한다.

    AI가 코드를 생성할 때 수십 개 파일이 연속으로 변경되므로,
    일정 시간(debounce_seconds) 동안 변경을 모은 후 한 번에 전송한다.
    """

    def __init__(self, debounce_seconds: float = 3.0) -> None:
        self._debounce = debounce_seconds
        self._files: set[str] = set()
        self._lock = threading.Lock()
        self._timer: threading.Timer | None = None
        self._callback: callable | None = None

    def set_callback(self, callback: callable) -> None:
        """디바운스 만료 시 호출할 콜백을 설정한다."""
        self._callback = callback

    def add(self, file_path: str) -> None:
        """변경된 파일을 버퍼에 추가한다."""
        with self._lock:
            self._files.add(file_path)
            # 타이머 리셋 (디바운스)
            if self._timer:
                self._timer.cancel()
            self._timer = threading.Timer(self._debounce, self._flush)
            self._timer.daemon = True
            self._timer.start()

    def _flush(self) -> None:
        """버퍼를 비우고 콜백을 호출한다."""
        with self._lock:
            if not self._files:
                return
            files = sorted(self._files)
            self._files.clear()
            self._timer = None

        if self._callback and files:
            self._callback(files)

    def pending_count(self) -> int:
        """현재 버퍼에 대기 중인 파일 수."""
        with self._lock:
            return len(self._files)


class VibeXEventHandler(FileSystemEventHandler):
    """watchdog 이벤트를 필터링하여 ChangeBuffer에 전달한다."""

    def __init__(
        self,
        buffer: ChangeBuffer,
        config: VibeXConfig,
        watch_root: Path,
    ) -> None:
        super().__init__()
        self._buffer = buffer
        self._config = config
        self._watch_root = watch_root.resolve()

        # 무시할 디렉토리
        self._ignored_dirs = set(config.rag.ignored_dirs) | _EXTRA_IGNORED
        # 지원 확장자
        self._extensions = set(config.rag.supported_extensions)

    def _should_ignore(self, path: str) -> bool:
        """무시해야 하는 경로인지 확인한다."""
        parts = Path(path).parts
        for part in parts:
            if part in self._ignored_dirs:
                return True
        return False

    def _is_supported(self, path: str) -> bool:
        """지원하는 파일 확장자인지 확인한다."""
        return Path(path).suffix in self._extensions

    def _to_relative(self, path: str) -> str:
        """절대 경로를 프로젝트 상대 경로로 변환한다."""
        try:
            return str(Path(path).resolve().relative_to(self._watch_root))
        except ValueError:
            return path

    def _handle(self, event: FileSystemEvent) -> None:
        """파일 이벤트를 처리한다."""
        if event.is_directory:
            return

        src = event.src_path
        if self._should_ignore(src):
            return
        if not self._is_supported(src):
            return

        relative = self._to_relative(src).replace("\\", "/")
        self._buffer.add(relative)

    def on_created(self, event: FileSystemEvent) -> None:
        self._handle(event)

    def on_modified(self, event: FileSystemEvent) -> None:
        self._handle(event)

    def on_moved(self, event: FileSystemEvent) -> None:
        self._handle(event)
        # 이동 대상도 추적
        if hasattr(event, "dest_path"):
            dest = event.dest_path
            if not event.is_directory and not self._should_ignore(dest) and self._is_supported(dest):
                relative = self._to_relative(dest).replace("\\", "/")
                self._buffer.add(relative)


class FileWatcher:
    """파일 변경을 감시하여 VIBE-X 서버에 자동 보고한다.

    Args:
        author: 작업자 이름
        server_url: VIBE-X 서버 주소 (예: http://localhost:8000)
        watch_path: 감시할 디렉토리 경로
        debounce_seconds: 디바운스 시간 (초)
        auto_release_minutes: 자동 해제 시간 (분). 0이면 비활성.
        config: VibeXConfig (없으면 자동 로드)
    """

    def __init__(
        self,
        author: str,
        server_url: str = "http://localhost:8000",
        watch_path: str = ".",
        debounce_seconds: float = 3.0,
        auto_release_minutes: int = 10,
        config: VibeXConfig | None = None,
    ) -> None:
        self._author = author
        self._server_url = server_url.rstrip("/")
        self._watch_path = Path(watch_path).resolve()
        self._auto_release_minutes = auto_release_minutes
        self._config = config or load_config()

        self._buffer = ChangeBuffer(debounce_seconds)
        self._buffer.set_callback(self._on_changes_collected)

        self._observer: Observer | None = None
        self._running = False
        self._last_activity: datetime | None = None
        self._auto_release_timer: threading.Timer | None = None
        self._total_files_sent = 0
        self._total_batches = 0

    def start(self) -> None:
        """파일 감시를 시작한다. Ctrl+C로 중지."""
        handler = VibeXEventHandler(
            self._buffer, self._config, self._watch_path,
        )

        self._observer = Observer()
        self._observer.schedule(handler, str(self._watch_path), recursive=True)
        self._observer.start()
        self._running = True

        logger.info(
            f"파일 워처 시작: author={self._author}, "
            f"path={self._watch_path}, server={self._server_url}"
        )

        try:
            while self._running:
                time.sleep(1)
        except KeyboardInterrupt:
            self.stop()

    def stop(self) -> None:
        """파일 감시를 중지하고 작업 영역을 해제한다."""
        self._running = False

        if self._auto_release_timer:
            self._auto_release_timer.cancel()

        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)

        # 서버에 zone 해제 요청
        self._release_zone()

        logger.info(
            f"파일 워처 중지: {self._total_batches}회 전송, "
            f"{self._total_files_sent}개 파일 감지"
        )

    def _on_changes_collected(self, files: list[str]) -> None:
        """디바운스 후 수집된 변경 파일을 서버에 전송한다."""
        self._last_activity = datetime.now()
        self._total_files_sent += len(files)
        self._total_batches += 1

        logger.info(f"변경 감지: {len(files)}개 파일 → 서버 전송")
        for f in files[:5]:
            logger.info(f"  + {f}")
        if len(files) > 5:
            logger.info(f"  ... 외 {len(files) - 5}개")

        self._send_to_server(files)
        self._reset_auto_release_timer()

    def _send_to_server(self, files: list[str], retries: int = 3) -> bool:
        """서버에 변경 파일을 전송한다."""
        url = f"{self._server_url}/api/work-zone/auto-update"
        payload = {
            "author": self._author,
            "files": files,
            "description": f"auto-detected ({len(files)} files)",
        }

        for attempt in range(retries):
            try:
                with httpx.Client(timeout=10) as client:
                    resp = client.post(url, json=payload)
                    data = resp.json()

                if data.get("conflicts"):
                    for c in data["conflicts"]:
                        conflicting = c.get("conflicting_author", "?")
                        overlap = c.get("overlapping_files", [])
                        logger.warning(
                            f"충돌 감지! {self._author} vs {conflicting}: "
                            f"{', '.join(overlap[:3])}"
                        )
                return True

            except Exception as e:
                if attempt < retries - 1:
                    wait = (attempt + 1) * 2
                    logger.warning(
                        f"서버 전송 실패 (재시도 {attempt + 1}/{retries}): {e}"
                    )
                    time.sleep(wait)
                else:
                    logger.error(f"서버 전송 최종 실패: {e}")

        return False

    def _release_zone(self) -> None:
        """서버에 작업 영역 해제를 요청한다."""
        url = f"{self._server_url}/api/work-zone/release"
        try:
            with httpx.Client(timeout=5) as client:
                client.post(url, json={"author": self._author})
            logger.info(f"작업 영역 해제 완료: {self._author}")
        except Exception as e:
            logger.warning(f"작업 영역 해제 실패: {e}")

    def _reset_auto_release_timer(self) -> None:
        """자동 해제 타이머를 리셋한다."""
        if self._auto_release_minutes <= 0:
            return

        if self._auto_release_timer:
            self._auto_release_timer.cancel()

        seconds = self._auto_release_minutes * 60
        self._auto_release_timer = threading.Timer(seconds, self._auto_release)
        self._auto_release_timer.daemon = True
        self._auto_release_timer.start()

    def _auto_release(self) -> None:
        """비활동 시간 초과로 작업 영역을 자동 해제한다."""
        logger.info(
            f"{self._auto_release_minutes}분 동안 변경 없음 → "
            f"'{self._author}' 작업 영역 자동 해제"
        )
        self._release_zone()
