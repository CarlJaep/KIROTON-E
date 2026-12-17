import { Spinner } from './common'

export default function TryOnButton({ canRun, loading, onClick, hasPhoto, hasGarment }) {
  const hint = loading
    ? '처리 중입니다'
    : !hasGarment && !hasPhoto ? '의류와 내 사진을 모두 올려 주세요'
    : !hasGarment ? '의류를 선택해 주세요'
    : !hasPhoto ? '내 사진을 올려 주세요' : '준비 완료'
  return (
    <div className="flex flex-col items-center gap-2 py-1">
      <button type="button" className="btn-primary min-w-64" disabled={!canRun || loading} aria-busy={loading} onClick={() => onClick()}>
        {loading ? (<><Spinner /> 착장 생성 중…</>) : '착장 확인해 보기'}
      </button>
      <p className="text-sm text-muted" aria-live="polite">{hint}</p>
    </div>
  )
}
