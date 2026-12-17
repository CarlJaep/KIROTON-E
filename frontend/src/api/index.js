import { USE_MOCK } from '../config'
import { mockApi } from './mock'
import { realApi } from './real'

// 환경변수 VITE_USE_MOCK 하나로 Mock/Real 이 전환된다. UI 는 이 객체만 사용한다.
export const api = USE_MOCK ? mockApi : realApi
export { ApiError } from './http'
export { USE_MOCK }
