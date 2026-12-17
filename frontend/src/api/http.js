import { resolveUrl } from '../config'

export class ApiError extends Error {
  constructor(code, message, status) {
    super(message)
    this.code = code
    this.status = status
  }
}

// 모든 Backend 호출의 공통 진입점. 오류는 항상 ApiError(code, message) 로 정규화한다.
export async function request(path, { method = 'GET', json, form, signal } = {}) {
  const init = { method, signal, headers: {} }
  if (json !== undefined) {
    init.headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(json)
  } else if (form) {
    init.body = form
  }

  let res
  try {
    res = await fetch(resolveUrl(path), init)
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError('network', '서버에 연결할 수 없습니다. Backend 실행 상태를 확인해 주세요.')
  }

  let data = null
  try {
    data = await res.json()
  } catch {
    /* JSON 이 아닌 응답 */
  }

  if (!res.ok) {
    throw new ApiError(
      data?.code || `http_${res.status}`,
      data?.message || `요청을 처리하지 못했습니다. (HTTP ${res.status})`,
      res.status,
    )
  }
  return data
}
