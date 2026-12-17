import ImageDropzone from './ImageDropzone'
import { SafeImg } from './common'
import { ACCEPT_ATTR } from '../constants'
import { validateImage } from '../state/useFitting'
import { useState } from 'react'

function OptionalViews({ views, onChange }) {
  const [error, setError] = useState('')
  return (
    <div className="mt-3 space-y-2">
      <p className="text-xs font-medium text-muted">추가 사진 (선택, 같은 사람)</p>
      <p className="text-xs text-muted">측면·후면 사진을 추가하면 몸통 두께와 체형을 더 정확하게 추정할 수 있어요.</p>
      {[["sideLeft", "왼쪽 측면"], ["sideRight", "오른쪽 측면"], ["back", "후면"]].map(([key, label]) => (
        <div key={key} className="flex items-center justify-between gap-3 text-xs">
          <label className="flex min-w-0 flex-1 items-center justify-between gap-2">
            <span>{label}</span>
            <input type="file" accept={ACCEPT_ATTR} className="max-w-44 text-xs" onChange={(event) => {
              const file = event.target.files?.[0]
              if (!file) return
              const message = validateImage(file)
              setError(message || '')
              if (!message) onChange(key, file)
              event.target.value = ''
            }} />
          </label>
          {views[key] && <span className="flex min-w-0 gap-1"><span className="max-w-24 truncate" title={views[key].name}>{views[key].name}</span><button type="button" onClick={() => onChange(key, null)} className="text-danger">삭제</button></span>}
        </div>
      ))}
      {error && <p role="alert" className="text-xs text-danger">{error}</p>}
    </div>
  )
}

function CatalogPicker({ clothes, selectedId, onSelect }) {
  return (
    <div className="mt-4">
      <p className="mb-2 text-xs font-medium text-muted">또는 카탈로그에서 선택</p>
      {clothes.status === 'loading' && <div className="skeleton h-14 rounded-xl" />}
      {clothes.status === 'error' && <p className="text-sm text-danger">카탈로그를 불러오지 못했습니다.</p>}
      {clothes.status === 'success' && clothes.items.length === 0 && <p className="text-sm text-muted">등록된 의류가 없습니다.</p>}
      {clothes.status === 'success' && (
        <ul className="flex gap-2 overflow-x-auto pb-1">
          {clothes.items.map((c) => (
            <li key={c.id} className="shrink-0">
              <button
                type="button"
                title={c.name}
                aria-label={`${c.name} 선택`}
                aria-pressed={selectedId === c.id}
                onClick={() => onSelect(c)}
                className={`h-14 w-14 overflow-hidden rounded-xl border-2 bg-soft transition hover:scale-105 ${selectedId === c.id ? 'border-accent' : 'border-transparent'}`}
              >
                <SafeImg src={c.image_url} alt={c.name} label={c.name} className="h-full w-full object-cover" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function ImageInputSection({ fitting, clothes }) {
  const { photo, setPhoto, views, setViewPhoto, garment, setUploadGarment, setCatalogGarment, clearGarment, height, setHeight } = fitting
  return (
    <section aria-labelledby="input-title">
      <h2 id="input-title" className="sr-only">이미지 입력</h2>
      <div className="grid gap-5 md:grid-cols-2">
        <div className="card flex min-w-0 flex-col">
          <div className="mb-3 flex items-baseline justify-between">
            <h3 className="section-title">의류</h3>
            <span className="text-xs text-muted">반팔 티셔츠</span>
          </div>
          <ImageDropzone
            id="garment-input"
            label="의류"
            icon="👕"
            hint="반팔 티셔츠 상품 이미지를 올려 주세요"
            preview={garment?.url}
            caption={garment?.name}
            onFile={setUploadGarment}
            onClear={clearGarment}
          />
          <CatalogPicker clothes={clothes} selectedId={garment?.kind === 'catalog' ? garment.id : null} onSelect={setCatalogGarment} />
        </div>

        <div className="card flex min-w-0 flex-col">
          <div className="mb-3 flex items-baseline justify-between">
            <h3 className="section-title">내 사진</h3>
            <span className="text-xs text-muted">정면 전신</span>
          </div>
          <ImageDropzone
            id="photo-input"
            label="내 사진"
            icon="🧍"
            hint="어깨와 골반이 보이는 정면 전신 사진, 한 명만"
            preview={photo?.url}
            caption={photo?.file.name}
            onFile={setPhoto}
            onClear={() => setPhoto(null)}
          />
          {photo && <OptionalViews views={views} onChange={setViewPhoto} />}
          <div className="mt-4 grid gap-3">
            <label className="flex items-center justify-between gap-3 text-sm">
              <span className="font-medium">키 <span className="font-normal text-muted">(선택, 145~205cm)</span></span>
              <span className="flex items-center gap-1.5">
                <input
                  type="number" inputMode="numeric" min="145" max="205" placeholder="175"
                  value={height} onChange={(e) => setHeight(e.target.value)}
                  className="w-24 rounded-xl border border-line bg-white px-3 py-2 text-right outline-none focus:border-accent"
                />
                <span className="text-muted">cm</span>
              </span>
            </label>
            <p className="text-xs leading-relaxed text-muted">
              사진은 3D 인체 모델 생성에만 쓰이며 외부로 전송되지 않고 임시로만 처리됩니다.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}

