"""VIBE-X 전체 플랫폼 pip 패키지 빌드 스크립트.

src/ 전체와 대시보드 정적 파일을 vibe_x/ 패키지 디렉토리로 복사하고
pip 빌드를 준비한다.

Usage:
    python build_package.py              # 소스 복사 + 대시보드 빌드
    python build_package.py --no-dashboard  # 소스만 복사 (대시보드 빌드 스킵)
    python build_package.py --build       # 소스 복사 + 대시보드 빌드 + pip 빌드
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

VIBE_X_ROOT = Path(__file__).parent              # vibe-x/
WORKSPACE = VIBE_X_ROOT.parent                   # daker/
PKG_DIR = VIBE_X_ROOT / "vibe_x"                 # vibe-x/vibe_x/
DASHBOARD_DIR = VIBE_X_ROOT / "dashboard"        # vibe-x/dashboard/

SRC_DIRS = [
    "src/shared",
    "src/layer2_rag",
    "src/layer3_agents",
    "src/layer4_collab",
    "src/layer5_dashboard",
]

# 배포에 포함하지 않을 파일
EXCLUDE_PATTERNS = {"__pycache__", ".pyc", ".pyo"}


def clean_generated(pkg_dir: Path) -> None:
    """이전 빌드에서 생성된 디렉토리를 정리한다."""
    for name in ["src", "static", "templates", "docs"]:
        target = pkg_dir / name
        if target.exists():
            shutil.rmtree(target)
            print(f"  [clean] {target}")


def copy_source(pkg_dir: Path) -> int:
    """VIBE-X 소스 코드를 패키지 디렉토리로 복사한다."""
    copied = 0

    for src_dir in SRC_DIRS:
        src = VIBE_X_ROOT / src_dir
        dst = pkg_dir / src_dir

        if not src.exists():
            print(f"  [skip] {src} (not found)")
            continue

        dst.mkdir(parents=True, exist_ok=True)

        for item in sorted(src.rglob("*")):
            if any(p in str(item) for p in EXCLUDE_PATTERNS):
                continue
            if item.is_file():
                rel = item.relative_to(src)
                target = dst / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
                copied += 1

    # src/__init__.py 생성
    src_init = pkg_dir / "src" / "__init__.py"
    if not src_init.exists():
        src_init.write_text("")
        copied += 1

    return copied


def copy_templates(pkg_dir: Path) -> int:
    """템플릿 파일을 복사한다."""
    src = VIBE_X_ROOT / "templates"
    dst = pkg_dir / "templates"
    if not src.exists():
        return 0

    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return sum(1 for _ in dst.rglob("*") if _.is_file())


def copy_docs(pkg_dir: Path) -> int:
    """docs 필수 파일을 복사한다."""
    src = VIBE_X_ROOT / "docs"
    dst = pkg_dir / "docs"
    if not src.exists():
        return 0

    dst.mkdir(parents=True, exist_ok=True)
    copied = 0
    for item in src.rglob("*"):
        if item.is_file() and item.suffix in (".md", ".txt", ".json"):
            rel = item.relative_to(src)
            target = dst / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            copied += 1
    return copied


def build_dashboard(pkg_dir: Path) -> bool:
    """Next.js 대시보드를 정적 빌드하여 패키지에 포함한다."""
    if not DASHBOARD_DIR.exists():
        print("  [skip] dashboard/ not found")
        return False

    # node_modules 확인
    if not (DASHBOARD_DIR / "node_modules").exists():
        print("  [npm] Installing dependencies...")
        result = subprocess.run(
            ["npm", "ci"],
            cwd=str(DASHBOARD_DIR),
            shell=True,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            print(f"  [error] npm ci failed: {result.stderr[:500]}")
            return False

    # 정적 빌드 (output: 'export')
    print("  [npm] Building dashboard (static export)...")
    env = os.environ.copy()
    env["BUILD_MODE"] = "export"

    result = subprocess.run(
        ["npm", "run", "build"],
        cwd=str(DASHBOARD_DIR),
        shell=True,
        capture_output=True,
        text=True,
        env=env,
    )
    if result.returncode != 0:
        print(f"  [error] npm run build failed: {result.stderr[:500]}")
        return False

    # out/ → vibe_x/static/ 복사
    out_dir = DASHBOARD_DIR / "out"
    if not out_dir.exists():
        print("  [error] dashboard/out/ not found after build")
        return False

    static_dst = pkg_dir / "static"
    if static_dst.exists():
        shutil.rmtree(static_dst)
    shutil.copytree(out_dir, static_dst)

    file_count = sum(1 for _ in static_dst.rglob("*") if _.is_file())
    print(f"  [dashboard] {file_count} files copied to vibe_x/static/")
    return True


def main() -> None:
    args = sys.argv[1:]
    skip_dashboard = "--no-dashboard" in args
    do_build = "--build" in args

    print("=" * 60)
    print("  VIBE-X Full Platform Package Builder")
    print("=" * 60)

    # 1. 정리
    print("\n[1/5] Cleaning previous build...")
    clean_generated(PKG_DIR)

    # 2. 소스 복사
    print("\n[2/5] Copying source code...")
    src_count = copy_source(PKG_DIR)
    print(f"  {src_count} source files copied")

    # 3. 템플릿 복사
    print("\n[3/5] Copying templates...")
    tmpl_count = copy_templates(PKG_DIR)
    print(f"  {tmpl_count} template files copied")

    # 4. 대시보드 빌드
    if skip_dashboard:
        print("\n[4/5] Dashboard build skipped (--no-dashboard)")
    else:
        print("\n[4/5] Building dashboard...")
        ok = build_dashboard(PKG_DIR)
        if not ok:
            print("  [warn] Dashboard build failed. Package will work without dashboard UI.")

    # 5. docs 복사
    print("\n[5/5] Copying docs...")
    doc_count = copy_docs(PKG_DIR)
    print(f"  {doc_count} doc files copied")

    print("\n" + "=" * 60)
    print("  Build complete!")
    print()
    print("  Next steps:")
    print("    pip install -e .               # 개발 모드 설치")
    print("    pip install build && python -m build  # .whl 빌드")
    print("=" * 60)

    if do_build:
        print("\n[pip] Building wheel...")
        subprocess.run(
            [sys.executable, "-m", "build"],
            cwd=str(VIBE_X_ROOT),
        )


if __name__ == "__main__":
    main()
