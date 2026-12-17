# 기반 모델과 공개 참고 자료

`makehuman-cc0.zip`에는 생성에 필요한 기반 메시, 형상 변위 및 의류 바인딩 데이터 8개만 담겨 있다. 원본 파일에 쓰인 저작자 및 CC0 표기를 유지했다.

- MakeHuman의 인체 기반 메시 `base.obj`와 성인 남성 형상 변위 3개는 MakeHuman의 [공식 저장소](https://github.com/makehumancommunity/makehuman)에서 가져왔다. [공식 CC0 자산 라이선스](https://static.makehumancommunity.org/about/license.html)
- `crude_male_shirt.obj`, `elvs_crude_t-shirt_male.mhclo`는 Elvaerwyn의 [Shirts 01](https://static.makehumancommunity.org/assets/assetpacks/shirts01.html) CC0 자산이다.
- `pants_wool.obj`, `toigo_wool_pants.mhclo`는 MargaretToigo의 [Pants 01](https://static.makehumancommunity.org/assets/assetpacks/pants01.html) CC0 자산이다.
- CC0 1.0 Universal [라이선스 전문](https://creativecommons.org/publicdomain/zero/1.0/legalcode)

압축 파일 SHA-256:
`b4301d83a778ec323d82febe9c43b7cdc9168dc56dc4c9068fbb7822f4bc08a4`

샘플 실행에 필요한 사진은 저장소에 포함하지 않고, `assets.py`가 원본 주소에서 다운로드한 후 SHA-256을 검증한다.

- 인체 사진 [Man-standing.jpg, CharlieCLC, 공개 도메인](https://commons.wikimedia.org/wiki/File:Man-standing.jpg)
- 티셔츠 사진 [T-shirt2.jpg, Elkagye, 공개 도메인](https://commons.wikimedia.org/wiki/File:T-shirt2.jpg)
- 인체 사진 분석 [Google MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker), 공식 경량 모델 파일은 최초 필요 시 다운로드한다.

생성되는 인체는 실제 사진 속 인물의 신원을 복제하는 아바타가 아니라 사진에서 추정한 상체 비율을 적용한 표준 모델이다.
