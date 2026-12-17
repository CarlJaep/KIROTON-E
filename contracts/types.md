# FitMirror 공통 타입 (contracts)

Spec(`.kiro/specs/fitmirror/`)이 단일 출처이다. 이 문서는 모듈 간 공유 타입을 요약한다. 변경은 M1 승인과 전원 합의를 거친다.

## Preferences (추천 입력)

```jsonc
{
  "category": "short_sleeve_tee",   // 필수. 의류 종류 필터
  "color": "white",                 // 선택. 선호 색상
  "style": "casual",                // 선택. 선호 스타일
  "fit": "regular",                 // 선택. 선호 핏
  "occasion": "daily",              // 선택. 착용 목적
  "height": 175                     // 선택. cm. size_fit 계산에 사용
}
```

> 단위 주의: `preferences.height`는 **cm**다(Backend `/api/recommend` 스키마와 동일, 예: 175).
> 3D 인체 API `/api/body`의 `height`는 **미터**(예: 1.75)이므로 혼동하지 않는다.

## 사진 기반 3D 착장

`/api/body`의 multipart 요청은 `photo`(정면), `side_photos`(선택, 최대 두 장), `back_photo`(선택), `height`, `client_id`를 받는다.

`/api/garment`의 multipart 요청은 `image` 또는 `catalog_id`와 함께 동일한 인체 사진을 `body_photo`, `side_photos`, `back_photo`, `height`로 전달할 수 있다. 맞춤 착장에는 인체 생성과 같은 사진 및 신장을 사용한다. 의류 응답의 `source`는 `generated`, `catalog`, `prebaked` 중 하나이며 `fallback_reason`은 선택적인 오류 코드이다. 실제 모드에서 의류 생성 실패 시 `garment_generation_failed`를 반환한다.

## Clothing (catalog.json 항목)

```jsonc
{
  "id": "ts_001",
  "name": "Basic Cotton Tee",
  "category": "short_sleeve_tee",
  "color": "white",
  "style": "casual",
  "fit": "regular",
  "occasion": "daily",
  "image_path": "data/clothes/images/ts_001.jpg",
  "glb_path": "data/garments_glb/ts_001.glb",
  "size_chart": {"total_length":70,"shoulder_width":46,"chest_width":52,"sleeve_length":22},
  "embedding": null,
  "source_url": "https://example.com/ts_001",
  "license_note": "demo-only"
}
```

필수: `id,name,category,color,style,fit,occasion,image_path,source_url,license_note`.
선택: `glb_path,size_chart,embedding`.

## Recommendation (추천 결과 항목)

```jsonc
{
  "id": "ts_007",
  "name": "Basic Cotton Tee",
  "category": "short_sleeve_tee",
  "image_url": "/static/clothes/ts_007.jpg",
  "rank": 1,
  "match_score": 87.4,              // 0..100. Spec 기준 필드명
  "score": 87.4,                    // match_score 별칭 (Member 1 지침 6 호환)
  "component_scores": {             // 사용된 항목만, 각 0..100
    "style": 90, "color": 82, "fit": 88, "occasion": 85
  },
  "reasons": ["선호 스타일 'casual' 일치", "선호 색상 'white' 일치"]
}
```

## 가중치 (contracts/weights.json)

style 0.30, color 0.25, fit 0.15, occasion 0.15, size_fit 0.15 (합 1).
입력이 없는 항목은 제외하고 사용된 가중치 합으로 재정규화한다.
`size_fit`는 `preferences.height`와 의류 `size_chart`가 모두 있을 때만 포함한다.
