import { useEffect, useState } from 'react'

export const MockBadge = () => (
  <span className="badge bg-amber-100 text-amber-800" title="실제 생성·추론이 아닌 임시 결과입니다">데모 결과</span>
)

export function Spinner({ className = 'h-5 w-5' }) {
  return <span className={`inline-block animate-spin rounded-full border-2 border-current border-t-transparent ${className}`} aria-hidden />
}

export function ErrorBox({ message, onRetry, retryLabel = '다시 시도' }) {
  return (
    <div role="alert" className="grid place-items-center p-6 text-center">
      <div className="max-w-sm">
        <div className="mx-auto mb-3 grid h-11 w-11 place-items-center rounded-full bg-red-50 text-xl text-danger" aria-hidden>!</div>
        <p className="font-semibold">문제가 발생했습니다</p>
        <p className="mt-1 text-sm text-muted">{message}</p>
        {onRetry && <button className="btn-secondary mt-4" onClick={onRetry}>{retryLabel}</button>}
      </div>
    </div>
  )
}

// loading 이 시작된 시점부터 경과 초를 센다.
export function useElapsed(active) {
  const [sec, setSec] = useState(0)
  useEffect(() => {
    if (!active) { setSec(0); return }
    const t0 = Date.now()
    const id = setInterval(() => setSec(Math.floor((Date.now() - t0) / 1000)), 500)
    return () => clearInterval(id)
  }, [active])
  return sec
}

// 상품 이미지는 Git 에 포함되지 않아(공유 드라이브 배포) 없을 수 있다. 실패하면 대체 표시를 보여준다.
export function SafeImg({ src, alt, className = '', label }) {
  const [failed, setFailed] = useState(false)
  useEffect(() => setFailed(false), [src])
  if (failed || !src) {
    return (
      <div role="img" aria-label={alt} className={`grid place-items-center bg-soft p-2 text-center text-[10px] leading-tight text-muted ${className}`}>
        {label || '이미지 없음'}
      </div>
    )
  }
  return <img src={src} alt={alt} className={className} loading="lazy" onError={() => setFailed(true)} />
}
