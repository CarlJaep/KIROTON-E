// Mock 모드 전용: 2D 탭 시연을 위해 사용자 사진 위에 의류 이미지를 단순 합성한다. (실제 합성이 아님)
const load = (src) =>
  new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => resolve(img)
    img.onerror = reject
    img.src = src
  })

export async function mockComposite(photoUrl, garmentUrl) {
  const [photo, garment] = await Promise.all([load(photoUrl), load(garmentUrl)])
  const W = 720
  const H = Math.round((photo.height / photo.width) * W)
  const canvas = document.createElement('canvas')
  canvas.width = W
  canvas.height = H
  const ctx = canvas.getContext('2d')
  ctx.drawImage(photo, 0, 0, W, H)
  const gw = W * 0.5
  const gh = (garment.height / garment.width) * gw
  ctx.globalAlpha = 0.85
  ctx.drawImage(garment, (W - gw) / 2, H * 0.17, gw, gh)
  return canvas.toDataURL('image/jpeg', 0.85)
}
