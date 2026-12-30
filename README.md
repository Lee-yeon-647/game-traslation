# game-traslation

게임 화면의 글자와 게임 소리를 한국어로 번역해 게임 위에 자막으로 보여주는 Windows 데스크톱 프로그램

> **현재 상태:** 1단계(화면 번역), 2단계(게임 소리 번역), 3단계(파파고 API 키 입력, 설치 파일)가 구현되어 있습니다. 실제 파파고 키 호출, 설치 마법사 화면, 실제 게임에서의 동작은 확인하지 않았습니다.

## 개요

외국어 게임을 하는 일반 게이머가 바로 쓸 수 있는 단순한 프로그램을 목표로 합니다. 수익 없이 무료로 배포합니다.

| 항목 | 내용 |
|---|---|
| 실행 환경 | Windows 데스크톱. 설치 파일은 Python 불필요, 소스 실행은 Python 3.12 |
| 원문 언어 | 일본어, 영어, 중국어(간체), 중국어(번체), 러시아어 (직접 선택) |
| 번역 언어 | 한국어 |
| 글자 인식 | RapidOCR (PaddleOCR 모델) |
| 음성 인식 | faster-whisper small, 사용자 PC의 CPU에서 실행 |
| 번역 엔진 | 기본: NLLB-200 distilled 600M int8, 사용자 PC의 CPU에서 실행 (CTranslate2) / 선택: 파파고 API (유료) |
| 화면 | PySide6 (Qt) |

## 기능

| 기능 | 설명 | 단계 | 상태 |
|---|---|---|---|
| 화면 번역 | 선택한 영역의 글자를 읽어 번역하고, 글자가 바뀌면 다시 번역합니다. | 1 | 구현 |
| 자막 오버레이 | 번역문을 게임 위에 표시합니다. 자막은 마우스 클릭을 통과시킵니다. | 1 | 구현 |
| 소리 번역 | 게임 소리를 번역해 화면 아래에 자막으로 표시합니다. 화면 번역과 따로 켜고 끕니다. | 2 | 구현 |
| 파파고 API 키 입력 | 본인의 키로 파파고를 선택해 번역합니다. | 3 | 구현 (실제 키 호출 미확인) |
| 설치 파일 | Python 없이 설치해 실행합니다. | 3 | 구현 (설치 마법사 화면 미확인) |

## 설치 및 실행

### 설치 파일

`GameTranslation-Setup-0.3.0.exe`(약 119MB)를 실행합니다.

- Python은 필요 없습니다. 64비트 Windows용이며, 현재 사용자 영역에 설치합니다.
- 번역·음성 인식 모델은 설치 파일에 없고 처음 사용할 때 내려받습니다.
- 코드 서명이 없어 Windows SmartScreen 경고가 나올 수 있습니다.
- 제거할 때 내려받은 모델, 설정, 저장한 파파고 키를 지울지 묻습니다. 기본값은 "아니오"입니다.
- 설치 파일을 내려받는 배포 위치는 확인 필요입니다. 직접 만드는 방법은 [설치 파일 빌드](#설치-파일-빌드)를 보세요.

### 소스에서 실행

1. [Python](https://www.python.org/downloads/) 3.12를 설치합니다. 다른 버전으로는 설치가 진행되지 않습니다.
2. 이 폴더의 `run.bat`을 더블클릭합니다. 처음에는 전용 가상환경을 만들고 필요한 패키지를 설치한 뒤 프로그램을 실행합니다.

### 사용 방법

1. 게임은 **창 모드** 또는 **테두리 없는 창 모드**로 실행합니다.
2. **게임 언어**와 **번역 방식**을 고릅니다.
3. **번역 영역 선택**을 눌러 글자가 나오는 곳을 드래그합니다. 영역을 고르면 번역이 바로 시작됩니다.
4. 게임 소리를 번역하려면 **소리 번역 시작**을 누릅니다. 영역 선택이나 화면 번역 없이도 쓸 수 있습니다.

| 단축키 | 동작 |
|---|---|
| `Ctrl+Alt+P` | 번역 시작/정지 |
| `Ctrl+Alt+R` | 번역 영역 선택 (취소: `Esc`) |
| `Ctrl+Alt+S` | 소리 번역 시작/정지 |

- 다른 프로그램이 같은 단축키를 쓰고 있으면 창의 버튼을 사용합니다.
- 영역은 모니터 하나 안에서 선택해야 합니다.
- 프로그램 창을 닫으면 종료됩니다.

## 소리 번역

- **게임 언어** 선택을 화면 번역과 함께 씁니다.
- 기본 스피커로 나가는 **모든 소리**를 듣습니다. 게임 소리뿐 아니라 음성 채팅, 음악, 다른 프로그램의 소리도 포함됩니다.
- 말이 끊기는 곳을 기준으로 나눠 번역하고, 자막은 화면 아래에 잠시 표시한 뒤 숨깁니다.
- 스피커가 음소거이거나 볼륨이 0이면 소리가 잡히지 않을 수 있습니다(개발 PC에서 무음 확인).

## 파파고 (선택)

- **유료**입니다. 네이버 클라우드 플랫폼(NCP)의 Papago Translation을 신청하고 **본인의** Client ID와 Client Secret을 발급받아야 하며, 요금은 글자 수에 따라 키 소유자에게 청구됩니다.
- **번역 방식**에서 파파고를 고르고 키를 입력한 뒤 **키 저장**을 누릅니다. **키 삭제**로 지울 수 있습니다.
- 키는 Windows DPAPI로 암호화해 `papago.bin`에 저장하며, 같은 Windows 계정에서만 풀립니다.
- 화면 번역은 타자 효과의 미완성 문장이 과금되지 않도록, 문장이 바뀌지 않고 약 2초 지난 뒤에 보냅니다. 글자가 계속 바뀌면 약 8초 뒤에는 보냅니다.
- 창에 파파고로 보낸 글자 수가 표시됩니다. 화면 번역과 소리 번역을 따로 세고 다시 시작하면 0부터 세므로, 청구 금액은 네이버 클라우드에서 확인합니다.
- 실제 파파고 키로 호출하는 것은 아직 확인하지 않았습니다.

## 처음 사용할 때의 내려받기

인터넷 연결이 필요합니다. 화면 번역과 소리 번역을 NLLB-200으로 모두 쓸 때, `run.bat`으로 실행하면 패키지까지 합쳐 약 1.4GB를 내려받습니다. 설치 파일은 패키지를 포함하므로 모델만 내려받습니다.

| 접속 대상 | 내려받는 것 | 시점 |
|---|---|---|
| PyPI | Python 패키지 (`requirements.lock`의 버전, 해시 확인) | `run.bat` 첫 실행 (설치 파일은 해당 없음) |
| `huggingface.co` | 번역 모델 약 630MB | NLLB-200으로 화면 또는 소리 번역 첫 시작 |
| `huggingface.co` | 음성 모델 faster-whisper small 약 486MB | 소리 번역 첫 시작 |
| `modelscope.cn` (중국 서버) | 러시아어 글자 인식 모델 약 8MB | 러시아어로 화면 번역을 처음 시작할 때 |

모델 파일은 해시로 검증한 뒤 사용하며, 내려받기가 끊기면 다음에 이어받습니다.

## 개인정보와 데이터

번역 방식에 따라 다릅니다.

| 번역 방식 | 네이버로 전송되는 것 |
|---|---|
| NLLB-200 (기본) | 없음. 내 PC에서 번역합니다. |
| 파파고 | 화면에서 읽은 글자와 소리에서 인식한 말(**음성 채팅 포함**) |

- 화면 이미지와 소리 자체는 저장하거나 전송하지 않습니다.
- 읽은 글자, 인식한 말, 번역문은 파일로 저장하지 않습니다.
- 데이터 폴더는 `%USERPROFILE%\.game-translation`입니다.

| 경로 | 내용 |
|---|---|
| `venv\` | `run.bat`이 만드는 전용 가상환경 |
| `models\` | 내려받은 모델 |
| `settings.json` | 선택한 언어, 번역 방식, 번역 영역 좌표 |
| `papago.bin` | 암호화한 파파고 키 |

환경 변수 `GAMETRANS_HOME`을 지정하면 `models\`, `settings.json`, `papago.bin`의 위치가 바뀝니다. 이 경우에도 제거 프로그램은 기본 데이터 폴더만 지웁니다.

## 알아둘 점

- 화면·소리 번역 자막은 프로그램이 다시 읽지 않도록 화면 캡처에서 제외합니다. 따라서 **게임 녹화, 방송, 스크린샷에도 자막이 나오지 않습니다.**
- 화면이 검게 읽힌다는 안내가 나오면 게임을 테두리 없는 창 모드로 바꿉니다.
- 메모리는 개발 PC 한 대에서 작업 메모리 약 1GB, 소리 번역을 쓸 때 최대 약 1.4GB로 측정했습니다. 다른 PC의 사용량, 최소 사양, 번역 속도는 확인 필요입니다.
- 다음은 아직 확인하지 않았습니다.
  - 다중 모니터
  - 전체 화면 모드
  - 실제 게임에서의 동작
  - 실제 파파고 키 호출
  - 설치 마법사 화면
  - 실제 게임 소리의 번역
  - 사용 중 출력 장치 전환
  - 음소거를 해제한 상태에서 스피커 소리 가져오기(루프백)

## 프로젝트 구조

```
run.bat               설치 확인 후 실행
requirements.txt      직접 의존성
requirements.lock     설치에 쓰는 버전·해시 고정 목록
gametrans/
  app.py              메인 창, 시작/정지, 영역 선택 흐름
  overlay.py          자막 창, 영역 선택 화면
  pipeline.py         화면 변화 감지, 화면·소리 번역 작업 스레드
  capture.py          화면 캡처
  ocr.py              글자 인식
  audio.py            스피커 소리 가져오기
  segmenter.py        소리를 발화 단위로 나누기
  speech.py           음성 인식
  translator.py       NLLB-200 번역
  papago.py           파파고 번역
  keystore.py         파파고 키 암호화 저장
  models.py           모델 내려받기와 해시 확인
  engines.py          모델 로드
  languages.py        지원 언어
  settings.py         설정 저장
  paths.py            데이터 폴더 경로
  geometry.py         좌표 변환, 자막 위치
  winapi.py           전역 단축키, 캡처 제외
  errors.py           사용자용 오류 메시지
launcher.py           설치본 시작 파일 (빌드 자체 점검 포함)
build.py              설치 파일 빌드
requirements-build.lock  빌드 도구 버전·해시 고정 목록
packaging/            Inno Setup 스크립트, 제3자 고지, 라이선스 원문
tests/test_core.py    단위 테스트
docs/PRODUCT_BRIEF.md 제품 의도 브리프
```

## 테스트

의존성이 설치된 Python 3.12 환경이 필요합니다. 프로젝트 폴더에서 실행합니다. `run.bat`이 만든 가상환경을 쓰는 경우(명령 프롬프트)는 다음과 같습니다.

```bat
"%USERPROFILE%\.game-translation\venv\Scripts\python.exe" -m unittest
```

해당 환경을 이미 활성화했다면 `python -m unittest`로 실행합니다.

## 설치 파일 빌드

Python 3.12 가상환경과 [Inno Setup](https://jrsoftware.org/isinfo.php)이 필요합니다. 프로젝트 폴더에서 가상환경을 활성화한 뒤 실행합니다.

```bat
pip install --require-hashes -r requirements.lock -r requirements-build.lock
python build.py
```

- 결과는 `%USERPROFILE%\.game-translation\build\installer`에 만들어집니다. 빌드 위치는 `GAMETRANS_BUILD`로 바꿀 수 있습니다.
- `ISCC.exe`를 찾지 못하면 환경 변수 `ISCC`에 경로를 지정합니다.

### 배포 전 남은 일

- [x] Python 3.12.10으로 다시 빌드
- [x] Intel 라이브러리(OpenMP, oneMKL) 라이선스 원문 담기

## 라이선스

- 이 저장소 자체의 라이선스: 미정 (확인 필요)
- **NLLB-200**: [CC-BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)
  - 출처: NLLB-200 (No Language Left Behind), Meta AI, CC-BY-NC 4.0
  - **비상업적 용도로만** 사용할 수 있습니다. 이 프로그램을 NLLB-200과 함께 유료로 판매하거나 광고 등으로 수익을 내는 방식은 이 조건에 맞지 않습니다.
  - 사용하는 파일은 Meta가 아닌 제3자가 int8로 변환한 [JustFrederik/nllb-200-distilled-600M-ct2-int8](https://huggingface.co/JustFrederik/nllb-200-distilled-600M-ct2-int8)입니다.
- 글자 인식은 PaddleOCR 모델, 음성 인식은 OpenAI Whisper 모델의 [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small) 변환본(MIT), 화면은 Qt(LGPL)를 사용합니다. 설치 파일의 제3자 고지는 `packaging/NOTICES.txt`를 바탕으로 만들어 설치 폴더에 `THIRD_PARTY_NOTICES.txt`와 `licenses\`로 넣습니다. Intel 라이브러리의 원문도 `licenses\`에 있고, 설치할 때 `packaging/EULA.txt` 약관에 동의해야 합니다. Intel OpenMP를 다시 배포하는 사람은 Intel EULA의 배포 조건(Intel에 대한 방어·배상 의무 포함)을 지켜야 합니다.
