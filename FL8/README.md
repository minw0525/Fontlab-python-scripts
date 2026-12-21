# FontLab 8

**[MW Manager 설치기 다운로드](https://raw.githubusercontent.com/minw0525/Fontlab-python-scripts/main/FL8/MW_install_FL8.vfpy)** · [스크립트 목록](#스크립트-목록) · [Script Shelf](#확장-기능) · [FontLab 9용 안내](../FL9/README.md)

FontLab 8에서 한글 조합과 테스트 문자열 생성, 글리프 편집, 자간 조정에 쓰는 도구 모음입니다. **MW Manager**에서 필요한 도구만 골라 설치할 수 있습니다.

## 처음 설치하기

1. 위 링크에서 `MW_install_FL8.vfpy` 한 파일만 저장합니다. 코드가 보이면 링크를 우클릭해 파일로 저장하세요.
2. **FontLab 8**을 실행하고 내려받은 파일을 FontLab 창으로 드래그합니다. MW Manager 창에서 설치 완료 메시지를 기다립니다.
3. **Scripts** 탭에서 원하는 스크립트 왼쪽의 원을 체크하고 하단의 **선택한 N개 설치**를 누릅니다.
4. FontLab의 **Scripts → MW Scripts**에서 설치한 스크립트를 실행합니다. 메뉴가 보이지 않으면 **Scripts → Refresh Scripts**를 누릅니다.

매니저를 다시 열려면 **Scripts → MW Manager**를 선택합니다. 설치할 때는 인터넷 연결이 필요합니다.

**MW Manager**, **Script Shelf**, **Sort Text By Form**은 FontLab 8만으로 사용할 수 있습니다. 나머지 스크립트는 [TypeRig](https://github.com/kateliev/TypeRig)을 별도로 설치해야 합니다. **의존성 필요**가 표시되면 항목 이름을 눌러 필요한 라이브러리를 확인하세요.

### 첫 실행 예시

1. **Sort Text By Form**을 설치하고 한글 폰트의 글리프 편집 창에 `나가다`를 입력합니다.
2. **Scripts → MW Scripts → MW: Sort Text By Form**을 실행합니다.
3. **정렬 순서**에서 **초성-중성-종성**을 선택하고 **정렬하기**를 누릅니다. 편집 창의 글자가 `가나다`로 바뀝니다.

> Sort Text By Form 1.1.2에서는 정렬 창 제목이 `Minwoo | Build Asterisk`로 표시됩니다. 창 안에 **정렬 순서**와 **정렬 예시**가 보이면 올바른 도구를 연 것입니다.

## 확장 기능

### [Script Shelf](Extensions/Script%20Shelf/)

자주 쓰는 스크립트를 버튼으로 등록해 두고 클릭 한 번으로 실행하는 패널입니다.

1. **Scripts → MW Manager**를 열고 **Extensions** 탭에서 **Script Shelf**를 체크하고 **선택한 1개 설치**를 누릅니다.
2. 작업을 저장하고 FontLab 8을 완전히 종료한 뒤 다시 엽니다. Script Shelf 패널이 자동으로 나타납니다.
3. 패널의 **+** 버튼을 누르고 실행할 `.py` 또는 `.vfpy` 파일을 선택합니다. **+** 버튼 위로 파일을 드래그해도 됩니다.

매니저로 설치한 스크립트는 FontLab 사용자 데이터 폴더의 `Scripts/MW Scripts/`에서 선택합니다. 첫 실행 예시를 따라 했다면 `Sort_Text_by_Form.py`를 선택하세요. macOS에서는 Finder의 **이동 → 폴더로 이동**에 아래 기본 경로를 붙여 넣으면 됩니다.

```text
~/Library/Application Support/FontLab/FontLab 8/Scripts/MW Scripts/
```

버튼을 드래그하면 순서가 바뀝니다. 버튼을 우클릭하면 이름을 바꾸거나 연결할 파일을 교체하거나 패널에서 버튼을 뺄 수 있습니다. 패널 제목을 드래그하면 도크에 붙이거나 독립 창으로 띄울 수 있습니다.

## 스크립트 목록

이름은 MW Manager에 표시되는 이름입니다. 각 링크에서 소스 코드를 볼 수 있습니다.

### 한글 조합과 테스트 문자열

| 스크립트 | 용도 |
| --- | --- |
| [Sort Text By Form](Scripts/Sort_Text_by_Form.py) | 편집 창의 한글을 초성·중성·종성의 우선순위에 따라 줄별로 정렬합니다. 공백과 한글 이외 문자는 제자리에 둡니다. |
| [Generate Hangeul Composition](Scripts/Generate_Hangeul_Composition.py) | 선택한 초성·중성·종성을 조합해 한글 음절을 만들고 정렬 순서와 줄바꿈을 지정합니다. |
| [Check Hangeul Module](Scripts/Check_Hangeul_Module.py) | 편집 중인 한글의 초성이나 받침을 바꿔 같은 자소가 여러 음절에서 어떻게 보이는지 비교합니다. |
| [Adhesiontext Korean](Scripts/Adhesiontext_Korean.py) | 선택한 한글 음절만으로 만들 수 있는 단어를 사전에서 찾아 테스트용 단어 목록을 만듭니다. |
| [Generate Shuffled String](Scripts/Generate_Shuffled_String.py) | 편집 창의 글리프를 무작위로 뽑아 지정한 길이의 문자열을 새 탭에 표시합니다. 같은 글리프가 반복될 수 있습니다. |

### 글리프 제작과 윤곽 편집

| 스크립트 | 용도 |
| --- | --- |
| [Build Hangul Reference Masks](Scripts/Build_Hangul_Reference_Masks.py) | 초성만 다른 글자의 윤곽을 마스크에 복사합니다. 예를 들어 ‘아’의 마스크에 ‘마’를 넣어 비교할 수 있습니다. |
| [Build CJK Global Guide](Scripts/Build_CJK_Global_Guide.py) | 지정한 여백을 기준으로 여러 글리프의 이미지 레이어에 공통 가이드 도형을 추가합니다. |
| [Build Asterisk](Scripts/Build_Asterisk.py) | `asterisk` 앵커를 중심으로 도형을 지정한 횟수만큼 회전 복제해 별표를 만듭니다. |
| [Toolbox Utilities](Scripts/Toolbox_Utilities.py) | 노드 복제, 가로·세로 간격 조정, 윤곽 전체 선택, 대칭 원 만들기 도구를 추가합니다. |
| [Projective Transform](Scripts/Projective_Transform.py) | 글리프 윤곽에 원근 변형을 적용합니다. |
| [Jitter Glyphs](Scripts/Jitter_Glyphs.py) | 윤곽의 노드를 무작위로 이동해 불규칙한 흔들림을 만듭니다. |
| [Wiggle Glyphs](Scripts/Wiggle_Glyphs.py) | 가로·세로 파장과 진폭을 조절해 윤곽을 물결 모양으로 변형합니다. |

### 컴포넌트와 글리프 관리

| 스크립트 | 용도 |
| --- | --- |
| [Expand Component Sources](Scripts/Expand_Component_Sources.py) | 편집 창의 글리프에 쓰인 컴포넌트 원본을 중복 없이 모아 새 탭에 표시합니다. |
| [Reset Component Layer](Scripts/Reset_Component_layer.py) | 컴포넌트가 참조하는 레이어 이름을 현재 글리프의 레이어 이름에 맞춥니다. |
| [Smart Component Widget](Scripts/Smart_Component_Widget.py) | 선택한 스마트 컴포넌트의 축 값을 조정합니다. |
| [Flag Glyphs](Scripts/Flag_Glyphs.py) | 편집 창에 있는 글리프 또는 폰트 창에서 선택한 글리프에 같은 색의 플래그를 지정합니다. |

### 글자 간격과 OpenType

| 스크립트 | 용도 |
| --- | --- |
| [Check Negative Side-bearing](Scripts/Check_Negative_Side-bearing.py) | 폰트 전체에서 왼쪽 또는 오른쪽 사이드베어링이 음수인 글리프를 찾아 편집 창에 모아 보여 줍니다. |
| [Interpolate Side Bearings](Scripts/Interpolate_Side_Bearings.py) | 축과 시작·끝 좌표를 지정해 중간 마스터의 사이드베어링을 보간합니다. |
| [Build palt Feature](Scripts/Build_palt_Feature.py) | `lsb`와 `rsb` 앵커 위치를 기준으로 비례 폭 조정값을 계산해 폰트의 `palt` 기능에 반영합니다. |

<details>
<summary>English · Script reference</summary>

Open `MW_install_FL8.vfpy` in FontLab 8. Select scripts in **MW Manager → Scripts**, then run them from **Scripts → MW Scripts**. All scripts except **Sort Text By Form** require [TypeRig](https://github.com/kateliev/TypeRig).

| Script | What it does |
| --- | --- |
| Sort Text By Form | Sorts Hangul syllables on each line by the chosen order of initials, vowels and finals. |
| Generate Hangeul Composition | Generates syllables from selected Hangul initials, vowels and finals. |
| Check Hangeul Module | Substitutes initials or finals in the current text to compare letterforms. |
| Adhesiontext Korean | Finds dictionary words made up of the selected Hangul syllables. |
| Generate Shuffled String | Samples glyphs from the edit window to create a random string of a specified length. |
| Build Hangul Reference Masks | Copies outlines into masks from syllables that share the same vowel and final but have a different initial. |
| Build CJK Global Guide | Adds a common guide shape to the image layers of multiple glyphs. |
| Build Asterisk | Rotates copies of shapes around the `asterisk` anchor. |
| Toolbox Utilities | Adds tools for duplicating and spacing nodes, selecting contours and building symmetrical circles. |
| Projective Transform | Applies a perspective transformation to glyph outlines. |
| Jitter Glyphs | Moves outline nodes at random. |
| Wiggle Glyphs | Distorts outlines using adjustable wavelengths and amplitudes. |
| Expand Component Sources | Opens the unique component sources of the current text in a new tab. |
| Reset Component Layer | Matches component layer references to the current glyph layer. |
| Smart Component Widget | Adjusts axis values for the selected smart component. |
| Flag Glyphs | Assigns a flag color to multiple glyphs. |
| Check Negative Side-bearing | Displays glyphs with a negative left or right sidebearing in the edit window. |
| Interpolate Side Bearings | Interpolates sidebearings between masters along a chosen axis. |
| Build palt Feature | Builds the OpenType `palt` feature from `lsb` and `rsb` anchors. |

</details>

## 지원 환경과 출처

macOS의 FontLab 8.4.2에서 설치와 실행을 확인했습니다. Windows와 FontLab 8.2에서는 아직 확인하지 않았습니다.

- [MIT 라이선스](../LICENSE) · [Hangulpy 및 TypeRig 관련 고지](../THIRD_PARTY_NOTICES.md)
- [Adhesiontext Korean에 사용한 국립국어원 《표준국어대사전》 표제어 420,071개의 출처와 가공 방법](Scripts/adhesiontext_korean/DATA_SOURCE.txt)
- [MW Manager 개발 및 배포 문서](../Documentation/MW_SCRIPT_MANAGER.md)
