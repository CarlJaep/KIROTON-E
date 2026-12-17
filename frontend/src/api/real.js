// 실제 Backend 호출. 응답 필드(snake_case)를 UI 에서 쓰는 camelCase 로 변환한다.
// 계약: .kiro/specs/fitmirror/design.md > Backend API
import { request } from './http'
import { getClientId, resolveUrl } from '../config'

const previewOf = (d) => d?.preview_url || d?.result_image_url || d?.image_url || null

export const realApi = {
  async health() {
    const d = await request('/api/health')
    return { status: d.status, providers: d.providers || {} }
  },

  async getClothes(category) {
    const q = category ? `?category=${encodeURIComponent(category)}` : ''
    const list = await request(`/api/clothes${q}`)
    return (Array.isArray(list) ? list : list.items || []).map((c) => ({
      ...c,
      image_url: resolveUrl(c.image_url),
    }))
  },

  // 인체 모델 생성. photo 는 File, height 는 cm(선택).
  async createBody({ photo, height }, { signal } = {}) {
    const form = new FormData()
    form.append('client_id', getClientId())
    if (photo) form.append('photo', photo)
    if (height) form.append('height', String(Number(height) / 100)) // API: 미터
    const d = await request('/api/body', { method: 'POST', form, signal })
    return {
      modelUrl: resolveUrl(d.model_url),
      measurements: d.measurements || null,
      source: d.source,
      elapsedMs: d.elapsed_ms,
      isMock: !!d.is_mock,
    }
  },

  // 의류 모델. garment: { kind:'catalog', id } | { kind:'upload', file }
  async getGarment(garment, { signal } = {}) {
    let d
    if (garment.kind === 'catalog') {
      d = await request('/api/garment', { method: 'POST', json: { catalog_id: garment.id }, signal })
    } else {
      const form = new FormData()
      form.append('image', garment.file)
      d = await request('/api/garment', { method: 'POST', form, signal })
    }
    return {
      modelUrl: resolveUrl(d.model_url),
      sizeSource: d.size_source,
      previewUrl: resolveUrl(previewOf(d)),
      isMock: !!d.is_mock,
    }
  },

  // 서버에 남은 이 사용자의 인체 모델 임시 파일 삭제 (Req 11.4)
  async reset() {
    return request('/api/reset', { method: 'POST', json: { client_id: getClientId() } })
  },

  async recommend(preferences, { signal } = {}) {
    const d = await request('/api/recommend', { method: 'POST', json: preferences, signal })
    return {
      isMock: !!d.is_mock,
      items: (d.items || []).slice(0, 5).map((it) => ({
        ...it,
        image_url: resolveUrl(it.image_url),
      })),
    }
  },
}
