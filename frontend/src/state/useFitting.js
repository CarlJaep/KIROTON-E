import { useCallback, useEffect, useRef, useState } from 'react'
import { api, USE_MOCK } from '../api'
import { mockComposite } from '../api/mockPreview'
import { ACCEPTED_TYPES, MAX_FILE_MB } from '../constants'

// 파일 검증. 통과하면 null, 실패하면 사용자 표시용 메시지를 돌려준다.
export function validateImage(file) {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return 'JPG, PNG, WEBP 형식의 이미지만 업로드할 수 있습니다.'
  }
  if (file.size > MAX_FILE_MB * 1024 * 1024) {
    return `파일 크기는 ${MAX_FILE_MB}MB 이하여야 합니다.`
  }
  return null
}

const revoke = (url) => url && url.startsWith('blob:') && URL.revokeObjectURL(url)

const IDLE = { status: 'idle', step: null, result: null, error: null }
const BODY_MODEL_REVISION = 'photo-joints-v5'

// 입력(사진/의류/키)과 착장 요청 상태를 한 곳에서 관리한다.
export function useFitting() {
  const [photo, setPhotoState] = useState(null) // { file, url }
  const [views, setViews] = useState({}) // optional sideLeft, sideRight, back files
  const [garment, setGarmentState] = useState(null) // { kind, id?, file?, name, url }
  const [height, setHeight] = useState('')
  const [fit, setFit] = useState(IDLE)

  const busy = useRef(false)
  const bodyCache = useRef(null) // { key, body } 사진/키가 같으면 인체 모델 재생성 생략

  useEffect(() => () => {
    revoke(photo?.url)
    revoke(garment?.url)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const setPhoto = useCallback((file) => {
    setPhotoState((prev) => {
      revoke(prev?.url)
      return file ? { file, url: URL.createObjectURL(file) } : null
    })
    bodyCache.current = null
    setViews({})
  }, [])

  const setViewPhoto = useCallback((view, file) => {
    setViews((previous) => ({ ...previous, [view]: file || null }))
    bodyCache.current = null
  }, [])

  const setUploadGarment = useCallback((file) => {
    setGarmentState((prev) => {
      revoke(prev?.url)
      return file ? { kind: 'upload', file, name: file.name, url: URL.createObjectURL(file) } : null
    })
  }, [])

  const setCatalogGarment = useCallback((item) => {
    setGarmentState((prev) => {
      revoke(prev?.url)
      return { kind: 'catalog', id: item.id, name: item.name, url: item.image_url }
    })
  }, [])

  const clearGarment = useCallback(() => {
    setGarmentState((prev) => {
      revoke(prev?.url)
      return null
    })
  }, [])

  const run = useCallback(
    async (garmentOverride) => {
      const g = garmentOverride || garment
      if (!photo || !g || busy.current) return
      busy.current = true
      setFit({ status: 'loading', step: 'body', result: null, error: null })
      try {
        const fileKey = (file) => file ? `${file.name}:${file.size}:${file.lastModified}` : ''
        const key = [BODY_MODEL_REVISION, fileKey(photo.file), height, fileKey(views.sideLeft), fileKey(views.sideRight), fileKey(views.back)].join(':')
        let body = bodyCache.current?.key === key ? bodyCache.current.body : null
        if (!body) {
          body = await api.createBody({ photo: photo.file, height, views })
          if (body.source === 'prebaked' && body.fallbackReason) {
            throw new Error(`사진으로 인체 모델을 생성하지 못했습니다. (${body.fallbackReason})`)
          }
          bodyCache.current = { key, body }
        }
        setFit((f) => ({ ...f, step: 'garment' }))
        const gm = await api.getGarment(g.kind === 'catalog' ? { kind: 'catalog', id: g.id } : g,
          { bodyPhoto: photo.file, height, views })

        let previewUrl = gm.previewUrl
        if (!previewUrl && USE_MOCK) {
          try {
            previewUrl = await mockComposite(photo.url, g.url)
          } catch {
            previewUrl = null
          }
        }
        setFit({
          status: 'success',
          step: null,
          error: null,
          result: {
            bodyUrl: body.modelUrl,
            garmentUrl: gm.modelUrl,
            previewUrl,
            measurements: body.measurements,
            source: body.source,
            fallbackReason: body.fallbackReason,
            garmentSource: gm.source,
            garmentFallbackReason: gm.fallbackReason,
            sizeSource: gm.sizeSource,
            isMock: body.isMock || gm.isMock,
            garmentName: g.name,
          },
        })
      } catch (e) {
        setFit({ status: 'error', step: null, result: null, error: e.message || '알 수 없는 오류가 발생했습니다.' })
      } finally {
        busy.current = false
      }
    },
    [photo, garment, height, views],
  )

  // 추천 카드의 착장 적용: 의류 입력을 바꾸고, 사진이 있으면 바로 착장을 갱신한다.
  const applyRecommended = useCallback(
    (item) => {
      setCatalogGarment(item)
      if (photo) run({ kind: 'catalog', id: item.id, name: item.name, url: item.image_url })
    },
    [photo, run, setCatalogGarment],
  )

  // 입력·결과를 모두 비우고 서버의 임시 모델도 삭제한다. 서버 오류는 UI 초기화를 막지 않는다.
  const resetAll = useCallback(() => {
    setPhoto(null)
    clearGarment()
    setHeight('')
    setFit(IDLE)
    bodyCache.current = null
    api.reset().catch(() => {})
  }, [setPhoto, clearGarment])

  return {
    photo, setPhoto, views, setViewPhoto,
    garment, setUploadGarment, setCatalogGarment, clearGarment,
    height, setHeight,
    fit, run, resetAll, applyRecommended,
    heightValid: height === '' || (Number(height) >= 145 && Number(height) <= 205),
    canRun:
      !!photo && !!garment && fit.status !== 'loading' &&
      (height === '' || (Number(height) >= 145 && Number(height) <= 205)),
  }
}
