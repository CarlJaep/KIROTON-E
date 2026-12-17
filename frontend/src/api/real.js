// 실제 Backend 호출. 응답 필드(snake_case)를 UI 에서 쓰는 camelCase 로 변환한다.
// 계약: .kiro/specs/fitmirror/design.md > Backend API
import { request } from './http'
import { getClientId, resolveUrl } from '../config'

// 주의: Backend 의 garment.preview_url 은 상품 이미지이지 2D 착장 결과가 아니다.
// 2D 결과는 Backend 가 result_image_url 을 줄 때만 사용한다.
const previewOf = (d) => d?.result_image_url || null

function appendViews(form, views = {}) {
  for (const side of [views.sideLeft, views.sideRight]) {
    if (side) form.append('side_photos', side)
  }
  if (views.back) form.append('back_photo', views.back)
}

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
  async createBody({ photo, height, views }, { signal } = {}) {
    const form = new FormData()
    form.append('client_id', getClientId())
    if (photo) form.append('photo', photo)
    appendViews(form, views)
    if (height) form.append('height', String(Number(height) / 100)) // API: 미터
    const d = await request('/api/body', { method: 'POST', form, signal })
    return {
      modelUrl: resolveUrl(d.model_url),
      measurements: d.measurements || null,
      source: d.source,
      fallbackReason: d.fallback_reason || null,
      elapsedMs: d.elapsed_ms,
      isMock: !!d.is_mock,
    }
  },

  // 의류 모델. garment: { kind:'catalog', id } | { kind:'upload', file }
  async getGarment(garment, { signal, bodyPhoto, height, views } = {}) {
    let d
    if (garment.kind === 'catalog' && !bodyPhoto) {
      d = await request('/api/garment', { method: 'POST', json: { catalog_id: garment.id, client_id: getClientId() }, signal })
    } else {
      const form = new FormData()
      if (garment.kind === 'catalog') form.append('catalog_id', garment.id)
      else form.append('image', garment.file)
      form.append('client_id', getClientId())
      if (bodyPhoto) form.append('body_photo', bodyPhoto)
      if (height) form.append('height', String(Number(height) / 100))
      appendViews(form, views)
      d = await request('/api/garment', { method: 'POST', form, signal })
    }
    return {
      modelUrl: resolveUrl(d.model_url),
      sizeSource: d.size_source,
      previewUrl: resolveUrl(previewOf(d)),
      source: d.source,
      fallbackReason: d.fallback_reason || null,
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
