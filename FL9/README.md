# FontLab 9

[저장소 ZIP 다운로드](https://github.com/minw0525/Fontlab-python-scripts/archive/refs/heads/main.zip) 후 압축을 풀고 `FL9` 폴더를 엽니다. macOS FontLab 9.1.9829와 내장 Python 3.11 기준입니다. Windows용 FontLab에서 직접 확인한 기능은 아직 없습니다. [Vertical Metrics](Extensions/Vertical%20Metrics/#설치)는 Wine에서 Windows x64용 Python으로 설치와 OpenType 조판을 시험했습니다.

## 확장 기능

[Extensions](Extensions/)에서 원하는 기능의 폴더를 열고 이름이 `Install`로 시작하는 `.vfpy` 파일을 **FontLab 9에서 한 번 실행**합니다. 설치기와 같은 폴더에 있는 `.py` 파일들이 필요합니다. 여러 버전의 FontLab을 사용한다면 Finder의 **다음으로 열기 → FontLab 9**를 선택합니다.

기존 `initScript.py`가 있다면 설치 전 사본을 보관하세요. 설치기는 사용자 데이터 폴더의 `initScript.py`에 시작 코드를 추가합니다. Vertical Metrics는 사용자 데이터 폴더의 `Vertical Metrics/`에 모듈을 설치합니다. 나머지 확장 기능은 기본 데이터 폴더의 `python/<Python 버전>/site-packages`를 사용합니다. 작업을 저장하고 FontLab을 완전히 종료한 뒤 다시 열면 자동으로 등록됩니다. 모든 확장 기능을 TypeRig 없이 사용할 수 있습니다.

| 기능 | 사용 위치 | 용도 |
| --- | --- | --- |
| [Script Shelf](Extensions/Script%20Shelf/) | Window → Panels → Custom Panels → Script Shelf | **+** 로 자주 쓰는 스크립트를 등록하고 드래그로 정렬합니다. |
| [Node Utilities](Extensions/Node%20Utilities/) | View → Widgets → Node Utilities, Contour | 선택한 노드를 버튼이나 단축키로 편집합니다. |
| [Smart Component Location](Extensions/Smart%20Component%20Location/) | View → Widgets → Smart Component Location | 선택한 스마트 컴포넌트의 축 값을 조절합니다. |
| [Glyph Flag Dots](Extensions/Glyph%20Flag%20Dots/) | View → Show Glyph Flag Dots | 편집 창에서 글리프별 플래그 색상을 표시합니다. |
| [Full Panel Tabs](Extensions/Full%20Panel%20Tabs/) | 세로 패널 탭에 자동 적용 | 탭 제목에 맞춰 길이를 조절합니다. |
| [Versions](Extensions/Versions/) | Window → Panels → Custom Panels → Versions | 저장한 VFC의 이력을 로컬 Git에 기록하고 이전 윤곽을 비교합니다. `/usr/bin/git`이 필요합니다. |
| [Vertical Metrics](Extensions/Vertical%20Metrics/) | Window → Panels → Custom Panels → Vertical Metrics | 세로 글줄에서 여백을 조절하고 `vert`·`vrt2`를 빌드합니다. [후처리 연결](Extensions/Vertical%20Metrics/#후처리-연결)로 세로쓰기 폰트 사본을 출력합니다. |

**업데이트**할 때는 새 폴더의 설치기를 다시 실행한 후 FontLab을 재시작합니다.

**자동 실행을 해제**하려면 FontLab을 종료하고 `initScript.py`를 백업한 뒤 해당 기능의 `# BEGIN 기능명`부터 짝이 맞는 `# END 기능명`까지 지웁니다. Versions는 `# BEGIN Versions`부터 `# END Versions`까지입니다. 다른 시작 코드는 그대로 둡니다.

## 일반 스크립트

아래 세 스크립트는 [FL8 원본](../FL8/Scripts/)을 그대로 사용하며 [TypeRig](https://github.com/kateliev/TypeRig)이 필요합니다. 원하는 `.py` 파일을 FontLab 9 사용자 데이터 폴더의 `Scripts`에 복사하고 재시작한 뒤 **Script** 메뉴에서 실행합니다.

Script Shelf에는 기본 스크립트가 없습니다. 기존에 등록한 버튼은 유지됩니다. **+** 를 누르면 FontLab 9 사용자 데이터 폴더의 `Scripts`가 열립니다. 다른 폴더의 스크립트도 선택할 수 있습니다.

| 스크립트 | 용도 |
| --- | --- |
| [Generate Hangeul Composition](../FL8/Scripts/Generate_Hangeul_Composition.py) | 선택한 초성·중성·종성으로 한글 문자열을 만듭니다. |
| [Generate Shuffled String](../FL8/Scripts/Generate_Shuffled_String.py) | 글리프 순서를 무작위로 섞어 문자열을 만듭니다. |
| [Build Hangul Reference Masks](../FL8/Scripts/Build_Hangul_Reference_Masks.py) | 한글 글리프에 참조용 마스크를 만듭니다. |

## 라이선스

직접 작성한 코드는 [MIT](LICENSE.txt)로 배포합니다. Generate Hangeul Composition의 한글 처리 코드에는 [Hangulpy 고지](../FL8/Scripts/LICENSES/Hangulpy-MIT.txt)가 포함됩니다. [외부 코드 및 데이터 출처](../THIRD_PARTY_NOTICES.md)
