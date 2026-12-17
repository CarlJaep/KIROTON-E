// 환경 설정. Mock/Real 전환과 Backend URL 은 여기서만 읽는다.
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

// Backend 가 돌려준 상대 경로(/static/...)는 API_BASE 를 붙이고,
// data:, blob:, http(s): 및 프런트 정적 파일(/mock/...)은 그대로 쓴다.
export function resolveUrl(url) {
  if (!url) return url
  if (/^(https?:|data:|blob:)/i.test(url)) return url
  if (url.startsWith('/mock/')) return url
  return `${API_BASE}${url.startsWith('/') ? '' : '/'}${url}`
}

// /api/reset 과 임시 파일 구분에 쓰는 익명 세션 ID. 탭을 닫으면 사라진다.
export function getClientId() {
  let id = sessionStorage.getItem('fitmirror_client_id')
  if (!id) {
    id = crypto.randomUUID()
    sessionStorage.setItem('fitmirror_client_id', id)
  }
  return id
}
