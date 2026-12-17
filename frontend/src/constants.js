// 선택지 정의. value 는 data/clothes/catalog.json(M1) 의 실제 값과 동일해야 한다.
// 카탈로그에 없는 값을 추가하면 추천에서 절대 매칭되지 않는다.
export const CATEGORY_OPTIONS = [{ value: 'short_sleeve_tee', label: '반팔 티셔츠' }]

export const COLOR_OPTIONS = [
  { value: 'white', label: '화이트', swatch: '#ffffff' },
  { value: 'black', label: '블랙', swatch: '#18181b' },
  { value: 'gray', label: '그레이', swatch: '#9ca3af' },
  { value: 'navy', label: '네이비', swatch: '#1e3a5f' },
  { value: 'beige', label: '베이지', swatch: '#d9c7a6' },
  { value: 'olive', label: '올리브', swatch: '#6b705c' },
  { value: 'red', label: '레드', swatch: '#c0392b' },
  { value: 'blue', label: '블루', swatch: '#2f6fdb' },
  { value: 'charcoal', label: '차콜', swatch: '#3a3a40' },
]

export const STYLE_OPTIONS = [
  { value: 'casual', label: '캐주얼' },
  { value: 'minimal', label: '미니멀' },
  { value: 'street', label: '스트리트' },
  { value: 'sporty', label: '스포티' },
  { value: 'formal', label: '포멀' },
]

export const FIT_OPTIONS = [
  { value: 'slim', label: '슬림' },
  { value: 'regular', label: '레귤러' },
  { value: 'oversized', label: '오버사이즈' },
]

export const OCCASION_OPTIONS = [
  { value: 'daily', label: '데일리' },
  { value: 'work', label: '출근·비즈니스' },
  { value: 'sport', label: '운동' },
]

export const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']
export const ACCEPT_ATTR = '.jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp'
export const MAX_FILE_MB = 10

export const labelOf = (options, value) =>
  options.find((o) => o.value === value)?.label ?? value
