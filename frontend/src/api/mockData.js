// Mock 전용 데이터. 실제 상품 이미지 대신 SVG 티셔츠 일러스트를 data URI 로 생성한다.
function tee(fill, stroke = '#00000022') {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 360">
<rect width="300" height="360" fill="#f4f4f2"/>
<path d="M105 50 Q150 80 195 50 L255 78 L282 140 L238 158 L228 132 L228 312 Q150 322 72 312 L72 132 L62 158 L18 140 L45 78 Z" fill="${fill}" stroke="${stroke}" stroke-width="2" stroke-linejoin="round"/>
<path d="M105 50 Q150 92 195 50" fill="none" stroke="${stroke}" stroke-width="3"/></svg>`
  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`
}

export const MOCK_CLOTHES = [
  { id: 'ts_001', name: 'Basic Cotton Tee', color: 'white', style: 'casual', fit: 'regular', occasion: 'daily', fill: '#ffffff', total_length: 70 },
  { id: 'ts_002', name: 'Heavy Boxy Tee', color: 'black', style: 'street', fit: 'oversized', occasion: 'daily', fill: '#1f1f23', total_length: 68 },
  { id: 'ts_003', name: 'Clean Slim Tee', color: 'gray', style: 'minimal', fit: 'slim', occasion: 'work', fill: '#b7bcc4', total_length: 66 },
  { id: 'ts_004', name: 'Navy Pique Tee', color: 'navy', style: 'classic', fit: 'regular', occasion: 'work', fill: '#26446b', total_length: 71 },
  { id: 'ts_005', name: 'Sand Relax Tee', color: 'beige', style: 'minimal', fit: 'oversized', occasion: 'date', fill: '#dccdb0', total_length: 72 },
  { id: 'ts_006', name: 'Active Dry Tee', color: 'black', style: 'sporty', fit: 'slim', occasion: 'sports', fill: '#2b2b30', total_length: 67 },
  { id: 'ts_007', name: 'Soft Stone Tee', color: 'gray', style: 'casual', fit: 'regular', occasion: 'date', fill: '#cfcac2', total_length: 69 },
].map((c) => ({
  ...c,
  category: 'short_sleeve_tee',
  image_url: tee(c.fill),
  size_chart: { total_length: c.total_length, shoulder_width: 46, chest_width: 52, sleeve_length: 22 },
}))

const REASON = {
  style: (v) => `선호 스타일 '${v}' 일치`,
  color: (v) => `선호 색상 '${v}' 일치`,
  fit: (v) => `선호 핏 '${v}' 일치`,
  occasion: (v) => `착용 목적 '${v}' 적합`,
}
const WEIGHTS = { style: 0.3, color: 0.25, fit: 0.15, occasion: 0.15 }

// 선호도 가중합(design.md 의 방식을 단순화). 입력된 항목만으로 재정규화한다. 결정적(같은 입력 → 같은 순위).
export function mockRecommend(pref) {
  const keys = Object.keys(WEIGHTS).filter((k) => pref[k])
  if (!keys.length) return []
  const total = keys.reduce((s, k) => s + WEIGHTS[k], 0)
  return MOCK_CLOTHES.map((c) => {
    const component_scores = {}
    const reasons = []
    let sum = 0
    keys.forEach((k) => {
      const hit = c[k] === pref[k]
      component_scores[k] = hit ? 100 : 20
      sum += WEIGHTS[k] * (hit ? 1 : 0.2)
      if (hit) reasons.push(REASON[k](pref[k]))
    })
    if (!reasons.length) reasons.push('입력한 취향과 일치하는 항목은 적지만 가장 가까운 후보입니다')
    return { ...c, match_score: Math.round((1000 * sum) / total) / 10, component_scores, reasons }
  })
    .sort((a, b) => b.match_score - a.match_score || a.id.localeCompare(b.id))
    .slice(0, 5)
    .map((c, i) => ({ ...c, rank: i + 1 }))
}
