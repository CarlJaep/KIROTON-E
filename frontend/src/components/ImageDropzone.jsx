import { useEffect, useRef, useState } from 'react'
import { ACCEPT_ATTR } from '../constants'
import { validateImage } from '../state/useFitting'
import { SafeImg } from './common'

// 클릭 / Drag & Drop 이미지 입력. 미리보기, 교체, 삭제, 형식 오류 안내를 담당한다.
export default function ImageDropzone({ id, label, hint, preview, caption, onFile, onClear, icon }) {
  const input = useRef(null)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState('')

  const accept = (file) => {
    if (!file) return
    const msg = validateImage(file)
    setError(msg || '')
    if (!msg) onFile(file)
  }

  // 미리보기가 바뀌면(카탈로그 선택 등) 이전 오류 메시지를 지운다.
  useEffect(() => { setError('') }, [preview])

  const open = () => input.current?.click()

  return (
    <div>
      <div
        role="button"
        tabIndex={0}
        aria-label={`${label} 이미지 선택`}
        onClick={open}
        onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), open())}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); accept(e.dataTransfer.files?.[0]) }}
        className={`group relative aspect-[4/5] w-full cursor-pointer overflow-hidden rounded-2xl border-2 border-dashed transition
          ${dragging ? 'border-accent bg-accent-soft' : preview ? 'border-transparent bg-soft' : 'border-line bg-canvas hover:border-accent/60 hover:bg-accent-soft/40'}`}
      >
        {preview ? (
          <>
            <SafeImg src={preview} alt={`${label} 미리보기`} label={caption || label} className="h-full w-full object-contain" />
            <div className="absolute inset-x-0 bottom-0 flex items-center justify-between gap-2 bg-gradient-to-t from-black/55 to-transparent p-3 text-white opacity-100 transition sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100">
              <span className="truncate text-xs">{caption || '클릭하거나 새 이미지를 놓아 교체'}</span>
              <span className="flex shrink-0 gap-2">
                <button type="button" className="rounded-full bg-white/90 px-3 py-1 text-xs font-medium text-ink hover:bg-white" onClick={(e) => { e.stopPropagation(); open() }}>교체</button>
                <button type="button" className="rounded-full bg-white/90 px-3 py-1 text-xs font-medium text-danger hover:bg-white" onClick={(e) => { e.stopPropagation(); setError(''); onClear() }}>삭제</button>
              </span>
            </div>
          </>
        ) : (
          <div className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
            <div className="grid h-14 w-14 place-items-center rounded-full bg-white text-2xl shadow-sm transition group-hover:scale-105" aria-hidden>{icon}</div>
            <p className="font-medium">{dragging ? '여기에 놓아 주세요' : '이미지를 끌어다 놓거나 클릭'}</p>
            <p className="text-sm text-muted">{hint}</p>
            <p className="text-xs text-muted">JPG · PNG · WEBP, 최대 10MB</p>
          </div>
        )}
        <input
          ref={input}
          id={id}
          type="file"
          accept={ACCEPT_ATTR}
          className="hidden"
          onChange={(e) => { accept(e.target.files?.[0]); e.target.value = '' }}
        />
      </div>
      {error && <p role="alert" className="mt-2 text-sm text-danger">{error}</p>}
    </div>
  )
}
