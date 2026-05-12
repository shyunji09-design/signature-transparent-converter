# 서명 투명배경 변환기

JPG/PNG 서명 이미지의 흰 배경을 자동으로 투명하게 변환해주는 데스크톱 앱입니다.

![Python](https://img.shields.io/badge/Python-3.10+-blue) ![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

## 주요 기능

- **드래그 앤 드롭** 또는 **클릭해서 파일 선택** 지원
- 흰색/밝은 배경 → 투명 PNG 자동 변환
- 서명 영역만 딱 맞게 크롭 후 일정 크기로 정규화
- 변환 전/후 체크무늬 썸네일 미리보기
- 변환 완료 후 **파일 열기 / 폴더 열기** 버튼 제공
- 배경 임계값 슬라이더로 세밀 조정 가능
- 여러 파일 동시 변환 지원

## 스크린샷

> 드롭 존에 파일을 드래그하면 즉시 투명 PNG로 변환·저장됩니다.

## 설치 및 실행

### 방법 1 — EXE 직접 실행 (Python 불필요)

`dist/SignatureTransparentConverter.exe` 파일을 로컬 폴더에 복사 후 더블클릭

> ⚠️ Windows SmartScreen 경고가 뜨면 **"추가 정보" → "실행"** 클릭

### 방법 2 — Python으로 실행

```bash
pip install customtkinter tkinterdnd2 pillow numpy
python 서명변환앱.py
```

## EXE 빌드

```bash
# 빌드_exe.bat 더블클릭 또는 아래 명령어 실행
python -m PyInstaller --onefile --windowed --name "SignatureTransparentConverter" \
  --icon app.ico \
  --add-data "<tkinterdnd2경로>;tkinterdnd2" \
  --add-data "<customtkinter경로>;customtkinter" \
  --collect-submodules customtkinter \
  서명변환앱.py
```

또는 `빌드_exe.bat`를 더블클릭하면 경로를 자동으로 찾아 빌드합니다.

## 사용 방법

1. 앱 실행
2. 서명 이미지(JPG/PNG)를 드래그하거나 클릭해서 선택
3. 자동으로 배경 제거 + 크롭 + 크기 정규화
4. 원본 파일 위치에 `파일명_투명.png`로 저장

### 설정 옵션

| 옵션 | 설명 |
|------|------|
| 배경 임계값 | 이 밝기보다 밝은 픽셀을 배경으로 처리 (기본값 210) |
| 출력 크기 | 300×150 / 400×200 / 500×250 / 600×300 px |
| 저장 위치 | 원본과 같은 폴더 또는 직접 지정 |

## 기술 스택

- Python 3.10+
- [customtkinter](https://github.com/TomSchimansky/CustomTkinter) — 모던 UI
- [tkinterdnd2](https://github.com/pmgagne/tkinterdnd2) — 드래그 앤 드롭
- [Pillow](https://python-pillow.org/) — 이미지 처리
- [NumPy](https://numpy.org/) — 픽셀 연산

## 라이선스

MIT
