@echo off
chcp 65001 >nul 2>&1
title VIBE-X File Watcher

echo.
echo  ╔═══════════════════════════════════════════╗
echo  ║     VIBE-X 바이브코딩 파일 감시기          ║
echo  ║                                           ║
echo  ║  AI가 수정하는 파일을 자동으로 감지하여    ║
echo  ║  팀원과의 충돌을 사전에 방지합니다.        ║
echo  ╚═══════════════════════════════════════════╝
echo.

set /p AUTHOR="  작업자 이름을 입력하세요: "
if "%AUTHOR%"=="" (
    echo  [오류] 작업자 이름은 필수입니다.
    pause
    exit /b 1
)

set /p SERVER="  서버 주소 (Enter = http://localhost:8000): "
if "%SERVER%"=="" set SERVER=http://localhost:8000

echo.
echo  ─────────────────────────────────────────
echo   작업자: %AUTHOR%
echo   서버:   %SERVER%
echo   감시:   현재 프로젝트 폴더
echo  ─────────────────────────────────────────
echo.
echo  파일 감시를 시작합니다. (Ctrl+C 로 중지)
echo.

cd /d "%~dp0vibe-x"
python cli.py watch --author %AUTHOR% --server %SERVER% --path ..

echo.
echo  파일 감시가 종료되었습니다.
pause
