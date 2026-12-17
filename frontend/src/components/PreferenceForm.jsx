import {
  CATEGORY_OPTIONS, COLOR_OPTIONS, FIT_OPTIONS, OCCASION_OPTIONS, STYLE_OPTIONS,
} from '../constants'
import { Spinner } from './common'

// 라디오 그룹(칩). 다시 누르면 선택 해제(선택 항목용).
function ChipGroup({ legend, required, options, value, onChange, swatch }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">
        {legend}
        <span className={`ml-1.5 text-xs font-normal ${required ? 'text-accent' : 'text-muted'}`}>{required ? '필수' : '선택'}</span>
      </legend>
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={legend}>
        {options.map((o) => (
          <button
            key={o.value} type="button" role="radio" aria-checked={value === o.value} data-on={value === o.value}
            className="chip inline-flex items-center gap-2"
            onClick={() => onChange(value === o.value && !required ? '' : o.value)}
          >
            {swatch && <span className="h-3.5 w-3.5 rounded-full border border-black/15" style={{ background: o.swatch }} aria-hidden />}
            {o.label}
          </button>
        ))}
      </div>
    </fieldset>
  )
}

export default function PreferenceForm({ prefs, setPrefs, onSubmit, loading, missing, height, setHeight }) {
  const set = (k) => (v) => setPrefs((p) => ({ ...p, [k]: v }))
  return (
    <form
      className="card"
      aria-labelledby="pref-title"
      onSubmit={(e) => { e.preventDefault(); onSubmit() }}
    >
      <h2 id="pref-title" className="section-title">나에게 맞는 옷 추천받기</h2>
      <p className="mt-1 text-sm text-muted">취향을 선택하면 가장 잘 맞는 의류 TOP 5를 추천해 드려요.</p>

      <div className="mt-5 grid gap-5 md:grid-cols-2">
        <ChipGroup legend="의류 종류" required options={CATEGORY_OPTIONS} value={prefs.category} onChange={set('category')} />
        <ChipGroup legend="선호 색상" required swatch options={COLOR_OPTIONS} value={prefs.color} onChange={set('color')} />
        <ChipGroup legend="선호 스타일" required options={STYLE_OPTIONS} value={prefs.style} onChange={set('style')} />
        <ChipGroup legend="선호 핏" options={FIT_OPTIONS} value={prefs.fit} onChange={set('fit')} />
        <ChipGroup legend="착용 목적" options={OCCASION_OPTIONS} value={prefs.occasion} onChange={set('occasion')} />
        <div>
          <label htmlFor="pref-height" className="mb-2 block text-sm font-medium">
            키<span className="ml-1.5 text-xs font-normal text-muted">선택 · 사이즈 적합도와 3D 크기 보정에 사용</span>
          </label>
          <div className="flex items-center gap-1.5">
            <input
              id="pref-height" type="number" inputMode="numeric" min="145" max="205" placeholder="175"
              value={height} onChange={(e) => setHeight(e.target.value)}
              className="w-28 rounded-xl border border-line bg-white px-3 py-2 text-right outline-none focus:border-accent"
            />
            <span className="text-sm text-muted">cm</span>
          </div>
        </div>
      </div>

      {missing.length > 0 && (
        <p role="alert" className="mt-4 text-sm text-danger">필수 항목을 선택해 주세요: {missing.join(', ')}</p>
      )}

      <div className="mt-6 flex justify-end">
        <button type="submit" className="btn-primary" disabled={loading} aria-busy={loading}>
          {loading ? (<><Spinner /> 추천 중…</>) : 'AI 추천 받기'}
        </button>
      </div>
    </form>
  )
}
