@echo off
rem 본선 시연용: 가장 최근 17:20 자동 실행 때 저장한 원본으로, 인터넷 없이 내일 예보를 다시 계산하고 기록과 대조한다.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
python src\forecast_tomorrow.py --replay last
echo.
pause
