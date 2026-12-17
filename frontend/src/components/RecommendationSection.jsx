import { CATEGORY_OPTIONS, COLOR_OPTIONS, FIT_OPTIONS, OCCASION_OPTIONS, STYLE_OPTIONS, labelOf } from '../constants'
import { ErrorBox, MockBadge, SafeImg } from './common'

function Card({ item, selected, disabled, onApply }) {
  return (
    <li className="rise flex flex-col overflow-hidden rounded-2xl border border-line bg-white transition hover:-translate-y-0.5 hover:shadow-lg">
      <div className="relative aspect-[4/5] bg-soft">
        <SafeImg src={item.image_url} alt={item.name} label={item.name} className="h-full w-full object-cover" />
        <span className="absolute left-3 top-3 grid h-8 min-w-8 place-items-center rounded-full bg-ink px-2 text-sm font-bold text-white">{item.rank}</span>
        <span className="absolute right-3 top-3 badge bg-white/95 text-accent-dark shadow-sm">{Math.round(item.match_score)}점</span>
      </div>
      <div className="flex flex-1 flex-col p-4">
        <h3 className="font-semibold leading-snug">{item.name}</h3>
        <p className="mt-1 text-xs text-muted">
          {[labelOf(CATEGORY_OPTIONS, item.category), labelOf(COLOR_OPTIONS, item.color), labelOf(STYLE_OPTIONS, item.style), labelOf(FIT_OPTIONS, item.fit)].filter(Boolean).join(' · ')}
        </p>
        <div className="mt-3" aria-label={`추천 점수 ${item.match_score}`}>
          <div className="h-1.5 overflow-hidden rounded-full bg-soft">
            <div className="h-full rounded-full bg-accent" style={{ width: `${Math.min(100, item.match_score)}%` }} />
          </div>
        </div>
        <ul className="mt-3 flex-1 space-y-1 text-xs leading-relaxed text-muted">
          {(item.reasons || []).slice(0, 3).map((r) => <li key={r} className="flex gap-1.5"><span aria-hidden>·</span><span>{r}</span></li>)}
        </ul>
        <button type="button" className={selected ? 'btn-secondary mt-4 w-full !border-accent !text-accent' : 'btn-primary mt-4 w-full !px-4 !py-2.5 !text-sm'} onClick={() => onApply(item)} disabled={disabled}>
          {selected ? '착용 중' : '착장 적용'}
        </button>
      </div>
    </li>
  )
}

export default function RecommendationSection({ rec, selectedId, busy, onApply, onRetry }) {
  const { status, items, isMock, error } = rec
  if (status === 'idle') return null
  return (
    <section aria-labelledby="rec-title">
      <div className="mb-3 flex items-center gap-2">
        <h2 id="rec-title" className="section-title">추천 결과</h2>
        {status === 'success' && isMock && <MockBadge />}
      </div>

      {status === 'loading' && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-5" aria-busy="true" aria-label="추천 결과 불러오는 중">
          {Array.from({ length: 5 }, (_, i) => <li key={i} className="skeleton aspect-[3/5] rounded-2xl" />)}
        </ul>
      )}
      {status === 'error' && <div className="card"><ErrorBox message={error} onRetry={onRetry} /></div>}
      {status === 'success' && items.length === 0 && (
        <div className="card text-center text-sm text-muted">조건에 맞는 추천 의류가 없습니다. 다른 취향으로 다시 시도해 보세요.</div>
      )}
      {status === 'success' && items.length > 0 && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-5">
          {items.map((it) => <Card key={it.id} item={it} selected={selectedId === it.id} disabled={busy} onApply={onApply} />)}
        </ul>
      )}
    </section>
  )
}

