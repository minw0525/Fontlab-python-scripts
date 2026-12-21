# 외부 코드와 데이터

아래 고지는 각 파일에서 가져온 부분에 적용됩니다. 스크립트를 따로 배포할 때도 해당 고지 전문을 함께 제공해 주세요.

## Hangulpy

[Ryan Rho와 Hyunwoo Cho의 Hangulpy](https://github.com/rhobot/Hangulpy/blob/c019b507901718a7fdbe17ca4ec5b8ed2379f0cb/Hangulpy.py)에서 유래한 한글 판별 및 자모 처리 코드에 [MIT 원문과 저작권 고지](FL8/Scripts/LICENSES/Hangulpy-MIT.txt)를 적용합니다.

- [Check Hangeul Module](FL8/Scripts/Check_Hangeul_Module.py)
- Generate Hangeul Composition · [FL8](FL8/Scripts/Generate_Hangeul_Composition.py) · [FL9](FL9/Scripts/Generate_Hangeul_Composition.py) · [FL9에 포함된 MIT 고지](FL9/Scripts/LICENSES/Hangulpy-MIT.txt)
- [Sort Text by Form](FL8/Scripts/Sort_Text_by_Form.py)
- [Adhesiontext Korean](FL8/Scripts/adhesiontext_korean/app.py)

## TypeRig

[Vassil Kateliev와 기여자들의 TypeRig](https://github.com/kateliev/TypeRig)은 일부 스크립트에서 별도로 설치해 사용하는 라이브러리입니다. 라이브러리 본체에는 설치한 버전의 이용 조건이 적용됩니다.

아래 구현은 2025년 공개본에서 일치하는 부분을 확인했습니다. 해당 부분의 [BSD 3-Clause 원문과 저작권 고지](FL8/Scripts/LICENSES/TypeRig-BSD-3-Clause.txt)는 [당시 LICENSE](https://github.com/kateliev/TypeRig/blob/b473cea8c941e609a7155beaae7062108fc0fa6a/LICENSE)를 기준으로 합니다.

| 사용 파일 | 참조한 구현 |
| --- | --- |
| [Wiggle Glyphs](FL8/Scripts/Wiggle_Glyphs.py) | [glyph.py의 노드 인덱스와 윤곽 위치 매핑](https://github.com/kateliev/TypeRig/blob/b473cea8c941e609a7155beaae7062108fc0fa6a/Lib/typerig/proxy/fl/objects/glyph.py#L932-L975) |
| [Jitter Glyphs](FL8/Scripts/Jitter_Glyphs.py), [Wiggle Glyphs](FL8/Scripts/Wiggle_Glyphs.py) | [TR-MatchContours.py의 미리보기용 윤곽 복제와 결합](https://github.com/kateliev/TypeRig/blob/b473cea8c941e609a7155beaae7062108fc0fa6a/Scripts/TypeRig%20Tools/TR-MatchContours.py#L171-L190) |

## Adhesiontext Korean 단어 목록

국립국어원 [《표준국어대사전》](https://stdict.korean.go.kr/) 기반의 420,071개 항목입니다. [korean-word-game/db](https://github.com/korean-word-game/db)의 2018년 발췌본으로 동일한 파일을 재현했습니다. [출처, 가공 방법 및 이용 조건](FL8/Scripts/adhesiontext_korean/DATA_SOURCE.txt)을 확인해 주세요.
