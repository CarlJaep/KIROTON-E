// 3D Fitting Viewer. 연결 지점(Props)만 고정하고 내부 렌더링은 Member 4 와 조율해 확장한다.
//
// Props
//   bodyUrl    : string  body.glb  URL (미터 단위 glTF 좌표계)
//   garmentUrl : string  tshirt.glb URL (body 와 같은 원점에서 정렬됨)
//
// 의류만 바뀌면 garmentUrl 만 변경되어 body.glb 는 다시 로드되지 않는다. (Req 4.6)
import { Component, Suspense, useRef, useState } from 'react'
import { Canvas } from '@react-three/fiber'
import { ContactShadows, OrbitControls, useGLTF } from '@react-three/drei'

// 카메라 기본값은 M4 참조 구현(integration/viewer/fitting-viewer.js)과 동일하다.
const HOME = { position: [0, 1.0, 4.2], target: [0, 0.9, 0] }

function Model({ url }) {
  const { scene } = useGLTF(url)
  return <primitive object={scene} />
}

class LoadBoundary extends Component {
  state = { error: null }
  static getDerivedStateFromError(error) {
    return { error }
  }
  componentDidUpdate(prev) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null })
  }
  render() {
    if (this.state.error) {
      return (
        <div className="absolute inset-0 grid place-items-center p-6 text-center">
          <div>
            <p className="font-semibold text-ink">3D 모델을 불러오지 못했습니다.</p>
            <p className="mt-1 text-sm text-muted">파일 경로 또는 서버 상태를 확인한 뒤 다시 시도해 주세요.</p>
            <button className="btn-secondary mt-4" onClick={this.props.onRetry}>다시 시도</button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}

export default function FittingViewer3D({ bodyUrl, garmentUrl, onRetry }) {
  const controls = useRef()
  const [showGarment, setShowGarment] = useState(true)
  const resetView = () => {
    const c = controls.current
    if (!c) return
    c.object.position.set(...HOME.position)
    c.target.set(...HOME.target)
    c.update()
  }

  return (
    <div className="relative h-full w-full" data-testid="viewer-container">
      <LoadBoundary resetKey={`${bodyUrl}|${garmentUrl}`} onRetry={onRetry}>
        <Canvas camera={{ position: HOME.position, fov: 35 }} dpr={[1, 2]}>
          <ambientLight intensity={0.7} />
          <directionalLight position={[3, 5, 4]} intensity={1.6} />
          <hemisphereLight args={['#ffffff', '#a39a91', 1.1]} />
          <directionalLight position={[-3, 3, -4]} intensity={0.75} />
          <Suspense fallback={null}>
            <Model url={bodyUrl} />
            {showGarment && <Model url={garmentUrl} />}
            <ContactShadows position={[0, 0, 0]} opacity={0.35} blur={2.4} scale={4} />
          </Suspense>
          <OrbitControls
            ref={controls}
            target={HOME.target}
            enablePan={false}
            minDistance={0.8}
            maxDistance={6}
            maxPolarAngle={Math.PI * 0.62}
          />
        </Canvas>
      </LoadBoundary>
      <div className="pointer-events-none absolute bottom-3 left-0 right-0 text-center text-xs text-muted">
        드래그로 회전 · 스크롤로 확대/축소
      </div>
      <div className="absolute right-3 top-3 flex gap-2">
        <button onClick={() => setShowGarment((v) => !v)} aria-pressed={!showGarment} className="btn-secondary !px-3 !py-1.5 text-xs">
          {showGarment ? '의류 숨기기' : '의류 보이기'}
        </button>
        <button onClick={resetView} className="btn-secondary !px-3 !py-1.5 text-xs">시점 초기화</button>
      </div>
    </div>
  )
}
