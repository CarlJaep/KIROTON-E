import { lazy, Suspense, useState } from 'react'
import { ErrorBox, MockBadge, Spinner, useElapsed } from './common'

// Three.js 는 용량이 크므로 3D 결과가 필요할 때 로드한다.
const FittingViewer3D = lazy(() => import('../viewer/FittingViewer3D'))

const STEP_LABEL = {
  body: '사진으로 3D 인체 모델을 만드는 중',
  garment: '의류 모델을 불러오는 중',
}

// Backend 가 주는 폴백 사유 코드(body_adapter) → 사용자 표시 문구
const FALLBACK_LABEL = {
  tool_python_missing: '3D 생성 도구 환경 없음',
  blender_not_found: 'Blender 없음',
  tool_timeout: '생성 시간 초과',
  tool_failed: '생성 도구 실패',
}

function Initial() {
  return (
    <div className="grid h-full place-items-center p-8 text-center">
      <div className="max-w-sm">
        <div className="mx-auto mb-4 grid h-16 w-16 place-items-center rounded-full bg-white text-3xl shadow-sm" aria-hidden>✨</div>
        <p className="text-lg font-semibold">착장 결과가 여기에 표시됩니다</p>
        <p className="mt-2 text-sm leading-relaxed text-muted">
          의류와 내 사진을 올린 뒤 ‘착장 확인해 보기’를 눌러 보세요. 결과는 3D로 회전하며 확인할 수 있습니다.
        </p>
      </div>
    </div>
  )
}

function Loading({ step }) {
  const sec = useElapsed(true)
  return (
    <div className="grid h-full place-items-center p-8 text-center" role="status" aria-live="polite">
      <div>
        <div className="relative mx-auto mb-6 h-24 w-24">
          <span className="absolute inset-0 animate-ping rounded-full bg-accent/15" />
          <span className="absolute inset-3 grid place-items-center rounded-full bg-white text-accent shadow"><Spinner className="h-7 w-7" /></span>
        </div>
        <p className="font-semibold">{STEP_LABEL[step] || '처리 중'}…</p>
        <p className="mt-1 text-sm text-muted">경과 {sec}초 · 잠시만 기다려 주세요</p>
      </div>
    </div>
  )
}

function Fallback() {
  return <div className="grid h-full place-items-center"><Spinner className="h-6 w-6 text-accent" /></div>
}

export default function FittingResultSection({ fit, onRetry }) {
  const { status, step, result, error } = fit
  const [tab, setTab] = useState('3d')
  const has2d = !!result?.previewUrl
  const view = has2d ? tab : '3d'

  return (
    <section aria-labelledby="result-title">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <h2 id="result-title" className="section-title">착장 결과</h2>
          {status === 'success' && result.isMock && <MockBadge />}
        </div>
        {status === 'success' && has2d && (
          <div role="tablist" aria-label="결과 보기 방식" className="inline-flex rounded-full border border-line bg-white p-1">
            {[['3d', '3D'], ['2d', '2D']].map(([k, label]) => (
              <button
                key={k} role="tab" aria-selected={view === k} onClick={() => setTab(k)}
                className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${view === k ? 'bg-ink text-white' : 'text-muted hover:text-ink'}`}
              >{label}</button>
            ))}
          </div>
        )}
      </div>

      <div className="relative h-[480px] overflow-hidden rounded-3xl border border-line bg-gradient-to-b from-white to-soft sm:h-[600px] lg:h-[680px]">
        {status === 'idle' && <Initial />}
        {status === 'loading' && <Loading step={step} />}
        {status === 'error' && <ErrorBox message={error} onRetry={onRetry} />}
        {status === 'success' && view === '3d' && (
          <Suspense fallback={<Fallback />}>
            <FittingViewer3D bodyUrl={result.bodyUrl} garmentUrl={result.garmentUrl} onRetry={onRetry} />
          </Suspense>
        )}
        {status === 'success' && view === '2d' && (
          <img src={result.previewUrl} alt="2D 착장 결과" className="rise h-full w-full object-contain" />
        )}
      </div>

      {status === 'success' && (
        <dl className="rise mt-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
          {result.garmentName && <div className="flex gap-1.5"><dt>의류</dt><dd className="font-medium text-ink">{result.garmentName}</dd></div>}
          {result.measurements?.height && <div className="flex gap-1.5"><dt>키</dt><dd className="font-medium text-ink">{result.measurements.height}cm</dd></div>}
          {result.measurements?.shoulder_width && <div className="flex gap-1.5"><dt>어깨 폭(추정)</dt><dd className="font-medium text-ink">{result.measurements.shoulder_width}cm</dd></div>}
          {result.measurements?.chest && <div className="flex gap-1.5"><dt>가슴둘레(추정)</dt><dd className="font-medium text-ink">{result.measurements.chest}cm</dd></div>}
          {result.sizeSource && <div className="flex gap-1.5"><dt>사이즈</dt><dd className="font-medium text-ink">{result.sizeSource === 'chart' ? '실측 반영' : '기본값'}</dd></div>}
          {result.source === 'prebaked' && <div className="flex gap-1.5"><dt>인체 모델</dt><dd className="font-medium text-ink">사전 생성 모델{result.fallbackReason && <span className="ml-1 font-normal text-muted">({FALLBACK_LABEL[result.fallbackReason] || result.fallbackReason})</span>}</dd></div>}
          {result.garmentSource === 'prebaked' && <div className="flex gap-1.5"><dt>의류 모델</dt><dd className="font-medium text-ink">데모 모델{result.garmentFallbackReason && <span className="ml-1 font-normal text-muted">({FALLBACK_LABEL[result.garmentFallbackReason] || result.garmentFallbackReason})</span>}</dd></div>}
        </dl>
      )}
    </section>
  )
}
