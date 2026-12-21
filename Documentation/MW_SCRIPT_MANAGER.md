# FL8 MW Manager

FontLab 8 내장 Python/PythonQt에서 실행하는 스크립트 및 확장 기능 매니저입니다. 고정 저장소 `minw0525/Fontlab-python-scripts`의 공개 매니페스트를 읽고, 선택한 패키지만 고정 커밋에서 다운로드합니다.

매니저 코드는 `FL8/manifest.json`이 지정한 고정 커밋에서 다운로드합니다. Python SSL이 누락되면 FontLab 내장 Qt HTTPS를 사용합니다. 상세한 검증 범위는 [검증 보고서](IMPLEMENTATION_STATUS.md)를 참고하세요.

## 사용자 사용법

1. 공개 저장소에서 `FL8/MW_install_FL8.vfpy`를 다운로드합니다.
2. FontLab에서 파일을 열거나 FontLab 창으로 드래그합니다.
3. **Scripts** 또는 **Extensions** 탭에서 항목 왼쪽 원을 체크하고 하단 **선택한 N개 설치 / 업데이트**를 누릅니다. 설치된 최신 항목은 중복 선택되지 않습니다. **업데이트 → 모두 선택**으로 설치한 항목을 일괄 갱신할 수 있습니다.
4. 설치한 스크립트는 **Scripts → MW Scripts**에서 실행합니다. 메뉴 즉시 갱신에 실패하면 FontLab을 재시작합니다.
5. 매니저는 **Scripts → MW Manager**에서 다시 엽니다. 새 버전이 있으면 상단의 **MW Manager 버전 업데이트**를 누르고 FontLab을 다시 시작합니다. 0.2.x 사용자는 처음 한 번 **설정 → 매니저 업데이트 / 복구**를 사용합니다.

### Script Shelf

**Extensions**에서 Script Shelf를 선택하고 하단 버튼으로 설치합니다. 기존 개별 설치본은 **개별 설치됨**으로 표시하며, 전환을 확인한 경우에만 FL8 시작 등록을 교체합니다. 개별 설치본의 모듈 파일과 패널 설정은 보존합니다. 제거하면 자동 실행이 해제되며 개별 설치본이 자동으로 다시 켜지지는 않습니다. 설치·업데이트·복원·제거는 FontLab을 다시 시작하면 적용됩니다.

매니저는 TypeRig 없이 동작합니다. 일부 스크립트에는 TypeRig이 필요하며, 미설치 시 호환 불가 상태를 표시합니다. TypeRig을 자동 설치하지 않습니다.

신규 설치 시 자동 업데이트는 기본으로 꺼져 있습니다. 매니저를 열면 카탈로그를 확인하고, 이미 설치된 항목 중 자동 업데이트가 켜져 있고 버전 고정이 해제된 항목만 갱신합니다. 항목의 이름 또는 오른쪽 화살표를 누르면 상세 창에서 자동 업데이트 및 현재 버전 유지를 설정할 수 있습니다. 제거와 롤백도 이 창에 있습니다. 매니저 갱신·상태 복구는 상단 **설정**에 있습니다. **이전 버전 복원**은 자동 업데이트를 끕니다. 수동 일괄 업데이트도 고정 버전은 건너뜁니다.

## 구현 파일

| 파일 | 역할 |
|---|---|
| `FL8/MW_install_FL8.vfpy` | 네트워크로 외부 부트스트랩 코드를 실행하지 않는 독립 설치기. 검토한 매니저 런타임을 내장 |
| `FL8/manager/main.py` | 버전별 매니저/스크립트 실행 진입점 |
| `FL8/manager/mwsm_core.py` | HTTPS, 검증, 저장소, 트랜잭션, 백업 복구, 롤백 |
| `FL8/manager/mwsm_host.py` | FontLab 데이터 경로, 의존성 검사, 메뉴 새로고침, 패키지 실행 |
| `FL8/manager/mwsm_ui.py` | PythonQt UI, 작업자 스레드와 메인 스레드 큐 처리 |
| `FL8/release-scripts.json` | 배포할 패키지의 명시적인 소스 파일 목록·개별 버전 |
| `tools/build_installer.py` | 현재 런타임으로 `.vfpy` 재생성 |
| `tools/build_manifest.py` | 실제 공개 커밋과 해시를 검증하여 `FL8/manifest.json` 생성 |
| `Documentation/upstream-audit.json` | 조사 커밋·파일 크기·SHA-256·import 전수 조사 결과 |

다운로드는 Python 표준 HTTPS를 우선 사용하며, 해당 기능이 없으면 FontLab 내장 Qt HTTPS를 사용합니다. Qt 네트워크 요청은 메인 스레드에서 비동기로 처리하고 기존 작업자 스레드에 결과를 전달합니다. 인증서 오류를 무시하지 않습니다. 매니저용 외부 Python, Git, pip, PyQt/PySide 설치는 필요하지 않습니다. 권장 버전과의 숫자 비교로 설치를 차단하지 않습니다.

## 개발자 배포 순서

스크립트나 패키지 파일을 수정할 때 원본의 `app_version`을 올린 뒤 `main`에 푸시합니다. 새 패키지는 `FL8/release-scripts.json`에 등록합니다. GitHub Actions가 공개 커밋의 버전과 SHA-256을 검증한 뒤 변경된 `FL8/manifest.json`을 `main`에 게시합니다. 이전 배포보다 낮은 버전이나 버전을 올리지 않은 파일 변경은 워크플로에서 거부됩니다.

매니저는 `FL8/manager/mwsm_core.py`의 `RUNTIME_VERSION`만 올립니다. 같은 워크플로가 설치기와 매니페스트를 함께 생성합니다. 로컬 빌드는 `python3 tools/build_installer.py`로 실행합니다. Script Shelf는 `Script Shelf.vfpy`의 `app_version`을 올립니다. 매니페스트의 `extensions` 목록에는 매니저가 직접 불러올 본체만 등록합니다.

수동으로 생성하거나 확인하려면 공개된 전체 40자리 커밋 SHA를 지정합니다.

```sh
python3 tools/build_manifest.py --manager-ref MANAGER_COMMIT_SHA --scripts-ref SCRIPTS_COMMIT_SHA --source-root .
```

macOS의 개발용 Python에서 CA 경로 누락 오류가 발생하면 기존 시스템 CA를 명시할 수 있습니다. `SSL_CERT_FILE=/etc/ssl/cert.pem python3 tools/build_manifest.py --manager-ref MANAGER_COMMIT_SHA --scripts-ref SCRIPTS_COMMIT_SHA`로 실행하며 인증서 검증은 유지합니다. 이는 FontLab 내부의 `_ssl` 라이브러리 누락과는 다른 문제입니다.

생성기는 코드와 자산을 고정 커밋에서 개별 다운로드하고 실제 SHA-256을 계산합니다. 매니저의 로컬 코드와 원격 코드가 다르거나 404가 발생하면 출력을 만들지 않습니다. 동일 ID/버전의 파일 내용 변경은 설치 시에도 거부합니다.

수동 배포 시 생성한 **`FL8/manifest.json`만 후속 커밋으로 게시**합니다. 가짜 커밋 SHA가 들어간 배포용 매니페스트는 제공하지 않습니다.
6. SSL이 동작하는 macOS 및 Windows FontLab에서 최초 설치와 PRD 수용 테스트를 수행한 후 정식 출시합니다. 현재는 미리보기 배포입니다.

## 테스트

개발자 환경에서 표준 라이브러리만으로 실행합니다.

```sh
python3 tools/build_installer.py
python3 -m unittest discover -s tests -v
```

`tests/fontlab_smoke.py`는 FontLab 내부에서 실행하는 별도의 **임시 폴더 검증용** 도구입니다. 감사 JSON과 동일한 원본 스냅샷 경로를 `run(snapshot)`에 넘깁니다. 배포용 카탈로그를 만들거나 실제 사용자 Scripts 폴더에 설치하지 않습니다. 사전 읽기는 실제 원본 모듈로 확인하지만 원본 GUI의 닫기 이벤트가 폰트 설정을 저장하므로 GUI는 실행하지 않습니다.

## 저장과 복구

설치 루트는 `flPreferences.instance().dataPath`에서 읽습니다. 실제 파일은 `script_manager/manager/<version>` 및 `script_manager/packages/<id>/<version>`에 있고, 메뉴에는 깊이 2 이내의 고정 실행 래퍼만 만듭니다. 매니저와 일반 스크립트만 설치하면 `initScript.py`를 변경하지 않습니다.

Script Shelf를 설치하면 기존 시작 파일이 있는 경우 `script_manager/initScript.before-MW.py.bak`에 사본을 보관하고 `initScript.py`에 `# BEGIN MW Manager FL8`부터 `# END MW Manager FL8`까지의 시작 코드를 등록합니다. 시작할 때 활성 버전의 파일을 검증한 후 패널을 불러옵니다. 업데이트와 롤백은 활성 버전만 바꿉니다. 제거 시 해당 블록만 삭제합니다. 변경되었거나 중복된 등록은 자동으로 덮어쓰지 않습니다.

- 파일 검증 완료 후 상태 파일을 `os.replace()`로 전환합니다. 설치 과정에서 내려받은 개별 스크립트를 실행하지 않습니다.
- 모든 쓰기 작업을 OS 파일 잠금으로 직렬화합니다. 비정상 종료 시 잠금은 OS가 해제하며, 남은 트랜잭션 저널은 다음 작업에서 복구합니다. 제거 도중 종료된 경우 다음 매니저 실행/작업 전에 복구가 필요할 수 있습니다.
- `state.json` 파싱 실패 시 임의로 새 상태를 만들지 않습니다. **상태 백업 복구**는 `state.backup.json`이 가리키는 활성 파일을 검증하고, 손상된 원본을 보존한 뒤 복구합니다. 백업의 파일도 없거나 수정되었으면 중단합니다.
- 로컬 수정·등록되지 않은 파일이 있는 패키지는 업데이트/제거하지 않습니다. 수정본을 별도로 보존한 뒤 원본과의 차이를 확인해야 합니다. 자동 강제 삭제 옵션은 없습니다.
- 직전 상태 백업과 과거 설치 버전은 보존합니다. 정상 작업의 staging은 정리하고 로그는 1MB 단위로 이전 파일 하나를 남깁니다. 과거 정상 버전의 자동 삭제는 구현하지 않았습니다.
- 오프라인에서는 유효한 캐시와 설치 목록을 표시합니다. 설치한 스크립트 실행에는 네트워크가 필요하지 않습니다.
- 이미 실행한 패키지의 Python/Qt 객체를 강제 재로딩하지 않습니다. 버전 변경 또는 다른 경로에서 로드된 동일 모듈 충돌 시 FontLab 재시작을 안내합니다.
- SHA-256은 매니페스트와 파일의 일치 검증이며 독립적인 배포 서명이 아닙니다.

## 알려진 제한

- macOS FontLab 8.4.2 내장 Python의 `_ssl` 로딩 오류는 내장 Qt의 Secure Transport 사용으로 우회합니다. Python과 Qt 모두 HTTPS를 제공하지 못할 때만 설치를 중단합니다. TLS 검증 해제, 시스템 Python 설치, FontLab 앱 번들 수정 같은 우회는 하지 않습니다.
- FontLab 시작 시 자동 확인 후크는 PRD의 MVP 예외에 따라 보류했습니다. 매니저 실행 시 확인은 구현되어 있습니다. 내부 캐시의 24시간 확인 기능은 후속 시작 후크에서 사용할 수 있습니다.
- Windows, FontLab 8.2, Python 3.10 실기기 검증은 남아 있습니다. Python 3.10 문법 파싱 검증은 런타임 검증을 대체하지 않습니다.

## 0.2.0 메뉴 이름 이전

새 설치는 검증된 원본 진입 파일의 `#FLM:` 줄과 파일명을 그대로 사용합니다. 기존 `MW · <id>` 래퍼는 매니저를 열 때 원본 이름으로 이전합니다. 패키지 ID·파일 내용·설치 버전은 바꾸지 않습니다. 사용자가 수정한 래퍼나 동명 파일이 있으면 중단하며, 이전 도중 종료된 작업은 저널로 복구합니다. 버전별 실제 코드 저장 구조는 유지합니다.
