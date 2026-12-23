# FontLab 8

**[MW Manager 설치기 다운로드](https://raw.githubusercontent.com/minw0525/Fontlab-python-scripts/main/FL8/MW_install_FL8.vfpy)** · [스크립트 목록](#스크립트-목록) · [Script Shelf](#확장-기능) · [FontLab 9용 안내](../FL9/README.md)

## 설치

1. `MW_install_FL8.vfpy`를 내려받아 FontLab 8 창에 드래그합니다.
2. MW Manager의 **Scripts** 탭에서 필요한 스크립트를 선택하고 **선택한 N개 설치**를 누릅니다.
3. FontLab의 **Scripts → MW Scripts** 메뉴에서 실행합니다.

매니저는 **Scripts → MW Manager**에서 다시 엽니다. 설치한 항목이 메뉴에 없으면 **Scripts → Refresh Scripts**를 누릅니다.

<img src="../Documentation/images/FL8/mw-manager.png" alt="MW Manager의 Scripts 탭에서 스크립트 두 개를 선택한 화면" width="640">

### 필요 환경

- 설치 시 인터넷 연결 필요
- MW Manager, Script Shelf, Sort Text By Form, Roughen Glyphs는 별도 라이브러리 없이 사용 가능
- 그 외 스크립트는 [TypeRig](https://github.com/kateliev/TypeRig) 필요

## 확장 기능

### [Script Shelf](Extensions/Script%20Shelf/)

자주 쓰는 스크립트를 버튼으로 등록해 실행하는 패널입니다.

<img src="../Documentation/images/FL8/script-shelf.png" alt="FontLab 8의 Classes 패널 아래에 스크립트 버튼 세 개를 등록한 Script Shelf" width="400">

1. MW Manager의 **Extensions** 탭에서 **Script Shelf**를 선택하고 **선택한 1개 설치**를 누릅니다.
2. FontLab 8을 재시작합니다. 닫은 패널은 **Window → Panels → Custom Panels → Script Shelf**에서 다시 열 수 있습니다.
3. 패널의 **+** 버튼을 눌러 `.py` 또는 `.vfpy` 파일을 선택하거나, 파일을 **+** 버튼 위로 드래그합니다.

버튼을 드래그해 순서를 바꾸고, 우클릭해 이름과 연결 파일을 변경하거나 버튼을 삭제합니다. 패널 제목을 드래그하면 도크에 붙이거나 별도 창으로 띄울 수 있습니다.

매니저로 설치한 스크립트는 사용자 데이터 폴더의 `Scripts/MW Scripts/`에 있습니다. macOS 기본 경로는 아래와 같습니다.

```text
~/Library/Application Support/FontLab/FontLab 8/Scripts/MW Scripts/
```

## 스크립트 목록

### 한글 조합과 테스트 문자열

| 스크립트 | 용도 |
| --- | --- |
| [Sort Text By Form](Scripts/Sort_Text_by_Form.py) | 초성·중성·종성의 우선순위에 따라 한글을 줄별로 정렬. 공백과 다른 문자의 위치는 유지 |
| [Generate Hangeul Composition](Scripts/Generate_Hangeul_Composition.py) | 선택한 초성·중성·종성으로 한글 음절 조합. 정렬 순서와 줄바꿈 지정 |
| [Check Hangeul Module](Scripts/Check_Hangeul_Module.py) | 편집 중인 문자열의 초성과 받침을 바꿔 한글 모듈 비교 |
| [Adhesiontext Korean](Scripts/Adhesiontext_Korean.py) | 선택한 한글 음절로만 구성된 단어를 사전에서 추출 |
| [Generate Shuffled String](Scripts/Generate_Shuffled_String.py) | 편집 창의 글리프를 무작위로 뽑아 지정한 길이의 문자열 생성 |

### 글리프 제작과 윤곽 편집

| 스크립트 | 용도 |
| --- | --- |
| [Build Hangul Reference Masks](Scripts/Build_Hangul_Reference_Masks.py) | 초성만 다른 글자의 윤곽을 대상 글리프의 마스크에 복사 |
| [Build CJK Global Guide](Scripts/Build_CJK_Global_Guide.py) | 지정한 여백에 맞춰 여러 글리프의 이미지 레이어에 공통 가이드 추가 |
| [Build Asterisk](Scripts/Build_Asterisk.py) | `asterisk` 앵커를 중심으로 도형을 회전 복제해 별표 제작 |
| [Toolbox Utilities](Scripts/Toolbox_Utilities.py) | 노드 복제, 가로·세로 간격 조정, 윤곽 전체 선택, 대칭 원 그리기 |
| [Projective Transform](Scripts/Projective_Transform.py) | 글리프 윤곽에 원근 변형 적용 |
| [Jitter Glyphs](Scripts/Jitter_Glyphs.py) | 윤곽의 노드를 무작위로 이동 |
| [Roughen Glyphs](Scripts/Stroke_and_Texture.py) | 현재 글리프의 획 굵기와 테두리 질감을 따로 또는 함께 조절 |
| [Wiggle Glyphs](Scripts/Wiggle_Glyphs.py) | 가로·세로 파장과 진폭을 조절해 윤곽을 물결 모양으로 변형 |

#### Roughen Glyphs

<img src="../Documentation/images/FL8/stroke-and-texture.png" alt="Roughen Glyphs의 원본과 변형 결과, 시안 여섯 개, 획 굵기와 질감 설정" width="900">

글리프를 선택하고 **MW: Roughen Glyphs**를 실행합니다. **획 굵기**와 **테두리 질감**은 각각 끄거나 켤 수 있습니다. 각 그룹의 **새 시드**를 누르면 해당 그룹의 시드만 바뀝니다. **시드 고정**을 체크한 상태에서도 직접 바꿀 수 있습니다.

**6개 생성**은 고정한 그룹의 현재 시드를 유지합니다. 예를 들어 획 굵기를 고정하고 테두리 질감만 바꿔 비교할 수 있습니다. 획 굵기는 필압 변화나 획의 휨이, 테두리 질감은 결 깊이가 0보다 클 때 시드를 바꿀 수 있습니다. 바꿀 수 있는 그룹이 모두 고정되면 **6개 생성**이 비활성화됩니다.

- 입력값을 바꾸면 현재 폰트의 `packageLib`에 있는 `com.Minwoo.RoughenGlyphs` 항목에 바로 기록합니다. 조절값, 두 시드와 잠금 여부, 그룹 상태, 보기 옵션, 윤곽 처리와 마스크 저장 설정을 기억합니다. 설정만 바꿔도 폰트가 수정 상태가 됩니다.
- **폰트를 VFC 또는 VFJ로 저장**하면 이름을 바꾸거나 다른 컴퓨터로 옮겨도 설정이 따라갑니다. 윤곽을 바꾸려면 **적용**을 누르세요. 폰트에 설정만 저장할 때는 적용할 필요가 없습니다.
- 이전 버전의 경로별 설정은 폰트에 저장된 값이 없을 때만 읽습니다. 이전 설정을 가져온 뒤 값을 바꾸거나 **적용**을 누르면 폰트에 기록됩니다. 기존 바로가기를 위해 파일명은 `Stroke_and_Texture.py`로 유지합니다.
- [시안이 없는 상태](../Documentation/images/FL8/stroke-and-texture-empty.png)에서도 시안 한 줄의 공간을 유지합니다. 시안이 늘어나면 가로로 스크롤합니다.
- **시안 추가**로 현재 결과를 저장하거나 **6개 생성**으로 새 시안을 만듭니다. 시안을 선택하면 수치와 시드, 그룹의 켜짐 상태, 핸들 접기와 단순화 설정이 복원됩니다. 시드 고정 체크는 그대로 유지됩니다. 값을 바꿔도 기존 시안은 남습니다.
- **노드 보기**를 켜면 원본과 결과의 노드와 핸들이 표시됩니다. 창 안에서 스페이스바를 누르고 있는 동안만 볼 수도 있습니다. Tab으로 버튼에 이동한 뒤 Enter로 실행합니다. **핸들 접기**는 곡선을 짧은 직선으로 바꾸고 **윤곽 단순화**는 세부 굴곡을 줄여 노드 수를 줄입니다.
- **이전**과 **다음**은 폰트 순서대로 이동합니다. FontLab에서 직접 글리프나 레이어를 바꿔도 미리보기가 자동으로 갱신됩니다. 시안은 현재 세션에서 글리프와 레이어별로 보관하며, 원본이 바뀌면 해당 목록을 비웁니다.
- **적용**을 눌러야 윤곽이 바뀝니다. **원본 마스크 저장**을 켜면 빈 마스크에 원본도 복사합니다. 기존 마스크에 도형이 있으면 적용을 중단합니다. 한 번의 실행 취소로 되돌릴 수 있습니다.

현재 레이어의 닫힌 일반 윤곽만 지원합니다. 글자 폭은 유지하지만 요소 안의 겹친 윤곽을 합치고 노드를 다시 만들기 때문에 다른 마스터와 호환되지 않을 수 있습니다.

### 컴포넌트와 글리프 관리

| 스크립트 | 용도 |
| --- | --- |
| [Expand Component Sources](Scripts/Expand_Component_Sources.py) | 편집 창에 쓰인 컴포넌트의 원본 글리프를 중복 없이 새 탭에 표시 |
| [Reset Component Layer](Scripts/Reset_Component_layer.py) | 컴포넌트가 참조하는 레이어 이름을 현재 레이어 이름에 맞춰 재설정 |
| [Smart Component Widget](Scripts/Smart_Component_Widget.py) | 선택한 스마트 컴포넌트의 축 값 조정 |
| [Flag Glyphs](Scripts/Flag_Glyphs.py) | 편집 창의 글리프 또는 폰트 창에서 선택한 글리프에 플래그 일괄 지정 |

### 글자 간격과 OpenType

| 스크립트 | 용도 |
| --- | --- |
| [Check Negative Side-bearing](Scripts/Check_Negative_Side-bearing.py) | 좌우 사이드베어링 중 하나라도 음수인 글리프를 찾아 편집 창에 표시 |
| [Interpolate Side Bearings](Scripts/Interpolate_Side_Bearings.py) | 지정한 축과 좌표 범위에서 중간 마스터의 사이드베어링 보간 |
| [Build palt Feature](Scripts/Build_palt_Feature.py) | `lsb`와 `rsb` 앵커 위치로 비례 폭 조정값을 계산해 `palt` 피처 생성 |

<details>
<summary>English · Script reference</summary>

Open `MW_install_FL8.vfpy` in FontLab 8. Select scripts in **MW Manager → Scripts**, then run them from **Scripts → MW Scripts**. All scripts except **Sort Text By Form** and **Roughen Glyphs** require [TypeRig](https://github.com/kateliev/TypeRig).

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
| [Roughen Glyphs](Scripts/Stroke_and_Texture.py) | Change either seed independently, even when locked. Generating six variants keeps locked seeds fixed. Inspect nodes before applying. Save the font as VFC or VFJ to keep settings with the document. Rebuilding nodes may break master compatibility. |
| Wiggle Glyphs | Distorts outlines using adjustable wavelengths and amplitudes. |
| Expand Component Sources | Opens the unique component sources of the current text in a new tab. |
| Reset Component Layer | Matches component layer references to the current glyph layer. |
| Smart Component Widget | Adjusts axis values for the selected smart component. |
| Flag Glyphs | Assigns a flag color to multiple glyphs. |
| Check Negative Side-bearing | Displays glyphs with a negative left or right sidebearing in the edit window. |
| Interpolate Side Bearings | Interpolates sidebearings between masters along a chosen axis. |
| Build palt Feature | Builds the OpenType `palt` feature from `lsb` and `rsb` anchors. |

</details>

## 테스트 환경과 출처

macOS에서 FontLab 8.4.2로 테스트했습니다. Windows와 FontLab 8.2에서는 테스트하지 않았습니다.

- [MIT 라이선스](../LICENSE) · [Hangulpy 및 TypeRig 관련 고지](../THIRD_PARTY_NOTICES.md)
- [Adhesiontext Korean에 사용한 국립국어원 《표준국어대사전》 표제어 420,071개의 출처와 가공 방법](Scripts/adhesiontext_korean/DATA_SOURCE.txt)
- [MW Manager 개발 및 배포 문서](../Documentation/MW_SCRIPT_MANAGER.md)
