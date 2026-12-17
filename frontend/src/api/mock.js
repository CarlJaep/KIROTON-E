// Mock API. realApi 와 동일한 시그니처·반환 형식을 가진다. 모든 결과에 isMock:true 가 붙는다.
import { MOCK_CLOTHES, mockRecommend } from './mockData'

const wait = (ms, signal) =>
  new Promise((resolve, reject) => {
    const t = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(t)
      reject(new DOMException('Aborted', 'AbortError'))
    })
  })

export const mockApi = {
  async health() {
    await wait(150)
    return { status: 'ok', providers: { body: 'mock', garment: 'mock', recommend: 'mock' } }
  },

  async getClothes() {
    await wait(200)
    return MOCK_CLOTHES
  },

  async createBody({ photo, height }, { signal } = {}) {
    await wait(1600, signal)
    const h = height ? Number(height) : 175
    return {
      modelUrl: '/mock/body.glb',
      measurements: { height: h, shoulder_width: 44, chest: 96, torso_length: 62 },
      source: 'prebaked',
      elapsedMs: 1600,
      isMock: true,
    }
  },

  async getGarment(garment, { signal } = {}) {
    await wait(garment.kind === 'upload' ? 1000 : 400, signal)
    return {
      modelUrl: '/mock/tshirt.glb',
      sizeSource: garment.kind === 'catalog' ? 'chart' : 'default',
      previewUrl: null,
      source: 'prebaked',
      fallbackReason: null,
      isMock: true,
    }
  },

  async reset() {
    await wait(100)
    return { deleted: true }
  },

  async recommend(preferences, { signal } = {}) {
    await wait(900, signal)
    return { items: mockRecommend(preferences), isMock: true }
  },
}
