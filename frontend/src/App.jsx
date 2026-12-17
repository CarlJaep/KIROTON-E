import { useCallback, useEffect, useRef, useState } from 'react'
import { api, USE_MOCK } from './api'
import { useFitting } from './state/useFitting'
import ImageInputSection from './components/ImageInputSection'
import TryOnButton from './components/TryOnButton'
import FittingResultSection from './components/FittingResultSection'
import PreferenceForm from './components/PreferenceForm'
import RecommendationSection from './components/RecommendationSection'

const REQUIRED = [['category', '의류 종류'], ['color', '선호 색상'], ['style', '선호 스타일']]

export default function App() {
  const fitting = useFitting()
  const [clothes, setClothes] = useState({ status: 'loading', items: [] })
  const [prefs, setPrefs] = useState({ category: 'short_sleeve_tee', color: '', style: '', fit: '', occasion: '' })
  const [missing, setMissing] = useState([])
  const [rec, setRec] = useState({ status: 'idle', items: [], isMock: false, error: null })
  const recBusy = useRef(false)
  const clothesRef = useRef([])
  clothesRef.current = clothes.items
  const resultRef = useRef(null)
  const [health, setHealth] = useState(null) // null=확인 중, false=연결 실패, 객체=정상

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(false))
    api.getClothes('short_sleeve_tee')
      .then((items) => setClothes({ status: 'success', items }))
      .catch(() => setClothes({ status: 'error', items: [] }))
  }, [])

  const requestRecommend = useCallback(async () => {
    const miss = REQUIRED.filter(([k]) => !prefs[k]).map(([, l]) => l)
    setMissing(miss)
    if (miss.length || recBusy.current) return
    recBusy.current = true
    setRec({ status: 'loading', items: [], isMock: false, error: null })
    try {
      const body = { ...prefs }
      Object.keys(body).forEach((k) => !body[k] && delete body[k])
      if (fitting.height) body.height = Number(fitting.height)
      const d = await api.recommend(body)
      // 추천 응답에 없는 속성(색상·스타일·핏)은 카탈로그에서 id 로 보완한다.
      const byId = new Map(clothesRef.current.map((c) => [c.id, c]))
      const items = d.items.map((it) => ({ ...byId.get(it.id), ...it }))
      setRec({ status: 'success', items, isMock: d.isMock, error: null })
    } catch (e) {
      setRec({ status: 'error', items: [], isMock: false, error: e.message })
    } finally {
      recBusy.current = false
    }
  }, [prefs, fitting.height])

  const run = () => fitting.run()
  const apply = (item) => {
    fitting.applyRecommended(item)
    if (fitting.photo) resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const loading = fitting.fit.status === 'loading'
  const selectedId = fitting.garment?.kind === 'catalog' ? fitting.garment.id : null

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-20 border-b border-line bg-canvas/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-baseline gap-2">
            <span className="text-xl font-bold tracking-tight">Fit<span className="text-accent">Mirror</span></span>
            <span className="hidden text-sm text-muted sm:inline">입어보고 고르는 3D 가상 착장</span>
          </div>
          <div className="flex items-center gap-2">
            {USE_MOCK && <span className="badge bg-amber-100 text-amber-800">Mock API 사용 중</span>}
            {!USE_MOCK && health === false && <span className="badge bg-red-100 text-danger">Backend 연결 실패</span>}
            {!USE_MOCK && health && (
              <span className={health.providers.body === 'real' && health.providers.garment === 'real' ? 'badge bg-emerald-100 text-emerald-800' : 'badge bg-amber-100 text-amber-800'} title={Object.entries(health.providers).map(([k, v]) => `${k}: ${v}`).join(' · ')}>
                {health.providers.body === 'real' && health.providers.garment === 'real' ? '3D 생성 모듈 연결됨' : '3D 데모 모듈 사용 중'}
              </span>
            )}
            <button type="button" className="btn-secondary !px-4 !py-1.5 text-xs" onClick={() => { fitting.resetAll(); setRec({ status: 'idle', items: [], isMock: false, error: null }) }}>
              초기화
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
        <ImageInputSection fitting={fitting} clothes={clothes} />
        <TryOnButton
          canRun={fitting.canRun} loading={loading} onClick={run}
          hasPhoto={!!fitting.photo} hasGarment={!!fitting.garment}
        />
        <div ref={resultRef} className="scroll-mt-20">
          <FittingResultSection fit={fitting.fit} onRetry={run} />
        </div>
        <PreferenceForm prefs={prefs} setPrefs={setPrefs} onSubmit={requestRecommend} loading={rec.status === 'loading'} missing={missing} height={fitting.height} setHeight={fitting.setHeight} />
        <RecommendationSection rec={rec} selectedId={selectedId} busy={loading} onApply={apply} onRetry={requestRecommend} />
      </main>

      <footer className="border-t border-line py-8 text-center text-xs text-muted">
        FitMirror · 착장은 공통 좌표계 정렬 방식이며 실시간 천 시뮬레이션이 아닙니다.
      </footer>
    </div>
  )
}
