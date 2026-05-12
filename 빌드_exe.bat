@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo =============================================
echo   서명변환앱 EXE 빌드 시작
echo =============================================
echo.

REM tkinterdnd2, customtkinter 리소스 포함 경로 자동 탐색
FOR /F "delims=" %%i IN ('python -c "import tkinterdnd2, os; print(os.path.dirname(tkinterdnd2.__file__))"') DO SET DND_PATH=%%i
FOR /F "delims=" %%i IN ('python -c "import customtkinter, os; print(os.path.dirname(customtkinter.__file__))"') DO SET CTK_PATH=%%i

echo [1/3] tkinterdnd2 경로: %DND_PATH%
echo [2/3] customtkinter 경로: %CTK_PATH%
echo.

pyinstaller ^
  --onefile ^
  --windowed ^
  --name "SignatureTransparentConverter" ^
  --icon "app.ico" ^
  --add-data "%DND_PATH%;tkinterdnd2" ^
  --add-data "%CTK_PATH%;customtkinter" ^
  --hidden-import "PIL._tkinter_finder" ^
  --hidden-import "customtkinter" ^
  --hidden-import "tkinterdnd2" ^
  --collect-submodules customtkinter ^
  "서명변환앱.py"

echo.
IF EXIST "dist\SignatureTransparentConverter.exe" (
  echo =============================================
  echo   빌드 완료!
  echo   위치: dist\SignatureTransparentConverter.exe
  echo =============================================
  explorer dist
) ELSE (
  echo [오류] 빌드 실패 - 위의 오류 메시지를 확인하세요.
)

pause
