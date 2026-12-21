# FontLab 8 Python Scripts


## MW Manager (미리보기)

[MW_install_FL8.vfpy 다운로드](https://raw.githubusercontent.com/minw0525/Fontlab-python-scripts/main/FL8/MW_install_FL8.vfpy)

FontLab에서 설치기를 열거나 창에 드래그하면 매니저를 설치합니다. **Scripts** 탭에서 스크립트를, **Extensions** 탭에서 확장 기능을 설치합니다.

매니저의 새 버전은 창 상단에서 직접 업데이트할 수 있습니다. 자동 업데이트는 기본적으로 꺼져 있습니다. 이름을 누르면 상세 정보와 제거·자동 업데이트·버전 고정 설정을 볼 수 있습니다. 메뉴의 원본 `#FLM:` 이름과 실행 파일명을 보존합니다. 매니저 자체에는 TypeRig이 필요하지 않으며, 일부 스크립트에는 TypeRig이 필요합니다.

Python SSL이 누락된 환경에서 FontLab 내장 Qt HTTPS를 사용합니다. 인증서 검증을 유지하며 별도 라이브러리 설치가 필요하지 않습니다. macOS FontLab 8.4.2에서 실제 사용자 폴더의 최초 설치·선택 패키지 설치·메뉴 등록을 확인했습니다. Windows 및 FontLab 8.2 실기기 검증도 남아 있습니다.

- [사용법 및 개발자 배포 절차](../Documentation/MW_SCRIPT_MANAGER.md)
- [구현·검증 결과와 알려진 제한](../Documentation/IMPLEMENTATION_STATUS.md)

## [확장 기능](Extensions/)

### [Script Shelf](Extensions/Script%20Shelf/)

자주 쓰는 스크립트를 패널에 모아 버튼 하나로 실행합니다. **+** 버튼으로 스크립트를 추가하고, 버튼을 드래그해 순서를 바꿉니다. 패널 제목을 드래그하면 도크에 붙이거나 독립 창으로 띄울 수 있습니다.

1. FontLab 8에서 **Scripts → MW Manager**를 열고 **Extensions** 탭을 선택합니다.
2. **Script Shelf**를 체크하고 **선택한 1개 설치**를 누릅니다.
3. FontLab 8을 완전히 종료한 뒤 다시 열면 Script Shelf 패널이 나타납니다.

**기존 설치본 전환**

`개별 설치됨`으로 표시되면 Script Shelf를 체크하고 **Script Shelf를 MW Manager로 전환**을 누릅니다. 전환을 확인하면 기존 모듈 파일과 패널 설정은 그대로 두고 FL8 시작 등록만 교체합니다.

**업데이트와 제거**

**Extensions** 탭에서 Script Shelf를 체크하고 **선택한 1개 업데이트**를 누릅니다. 이름을 클릭하면 **이전 버전 복원**과 **제거**를 선택할 수 있습니다. 변경 사항은 FontLab 8을 다시 시작하면 적용됩니다. 제거 후에는 기존 개별 설치본도 자동으로 실행되지 않습니다.

**매니저 없이 설치하기**

[Script Shelf 폴더](Extensions/Script%20Shelf/)의 `Install Script Shelf.vfpy`와 `Script Shelf.vfpy`를 같은 폴더에 저장한 뒤 FontLab 8에서 `Install Script Shelf.vfpy`를 한 번 실행합니다.

## 라이선스와 출처

직접 작성한 코드의 [MIT 라이선스](../LICENSE)와 [외부 코드 고지](../THIRD_PARTY_NOTICES.md)를 확인해 주세요. 매니저로 설치하면 각 패키지에 해당 고지가 함께 들어갑니다. 수동으로 배포할 때는 [LICENSE.txt](Scripts/LICENSE.txt)와 해당 외부 고지를 함께 제공해 주세요.

## [스크립트 목록](Scripts/)

*   **`Adhesiontext_Korean.py` + `adhesiontext_korean/`**
    *   선택한 한글 음절, 혹은 선택한 범위 내의 한글 음절을 조합하여 랜덤한 한국어 단어 목록을 생성합니다.
    *   Generates a list of random Korean words by combining selected Hangul syllables or syllables within a selected range.
    *   [국립국어원 《표준국어대사전》 기반 단어 420,071개의 출처와 이용 조건](Scripts/adhesiontext_korean/DATA_SOURCE.txt)

*   **`Check_Negative_Side-bearing.py`**
    *   음수 사이드 베어링이 있는 글리프를 확인하고 플래그를 지정합니다.
    *   Checks for glyphs with negative side-bearings and flags them.

*   **`Check_Hangeul_Module.py`**
    *   현재 편집 중인 문자열의 초성과 종성을 선택한 자소로 치환해 한글 모듈을 확인합니다.
    *   Checks Hangul modules by substituting the initial (Choseong) and final (Jongseong) consonants of the current string with selected ones.

*   **`Expand_Component_Sources.py`**
    *   현재 편집 창의 글리프들을 구성하는 모든 컴포넌트를 새 창에 나열합니다.
    *   Lists all components that make up the glyphs in the current editing window in a new window.

*   **`Flag_Glyphs.py`**
    *   선택된 글리프에 플래그를 일괄적으로 지정합니다.
    *   Applies a flag to all selected glyphs.

*   **`Generate_Hangeul_Composition.py`**
    *   선택한 초성, 중성, 종성을 조합해 한글 문자열을 생성합니다.
    *   Generates Hangul strings by combining selected initial, medial, and final consonants (Choseong, Jungseong, Jongseong).

*   **`Jitter_Glyphs.py`**
    *   선택한 글리프의 윤곽선을 무작위로 이동시켜 지터 효과를 생성합니다.
    *   Creates a jitter effect by randomly moving the points on the outlines of selected glyphs.

*   **`Projective_Transform.py`**
    *   선택한 글리프 목록에 원근 변환을 적용합니다.
    *   Applies a projective transformation to the selected glyphs.

*   **`Reset_Component_layer.py`**
    *   컴포넌트 레이어를 재설정합니다.
    *   Resets the component layer.

*   **`Wiggle_Glyphs.py`**
    *   선택한 글리프의 윤곽선을 조작하여 글리프에 위글 효과를 추가합니다.
    *   Adds a wiggle effect to glyphs by manipulating the points on their outlines.
