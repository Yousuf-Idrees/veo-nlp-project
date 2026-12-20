// Convert a picture into the raw frame format the ESP32/OV7670 will send.
// The backend only accepts raw pixels (no JPEG/PNG), so the browser does what the
// camera will do: fixed small resolution, gray8 or RGB565. Results are SIMULATED.

import type { PixelFormat } from '../types/api'

export interface FrameSpec {
  width: number
  height: number
  format: PixelFormat
}

export const FRAME_SPECS: Record<string, FrameSpec> = {
  qvga_gray: { width: 320, height: 240, format: 'gray8' }, // best measured OCR (docs/testing.md)
  qqvga_rgb565: { width: 160, height: 120, format: 'rgb565_be' },
}

/** RGBA (canvas ImageData) -> 1 byte/pixel gray, same weights as OpenCV BGR2GRAY. */
export function rgbaToGray8(rgba: Uint8ClampedArray): Uint8Array {
  const out = new Uint8Array(rgba.length / 4)
  for (let i = 0, p = 0; p < out.length; i += 4, p++) {
    out[p] = Math.round(0.299 * rgba[i] + 0.587 * rgba[i + 1] + 0.114 * rgba[i + 2])
  }
  return out
}

/** RGBA -> RGB565, 2 bytes/pixel, high byte first (matches backend `rgb565_be`). */
export function rgbaToRgb565be(rgba: Uint8ClampedArray): Uint8Array {
  const out = new Uint8Array((rgba.length / 4) * 2)
  for (let i = 0, o = 0; i < rgba.length; i += 4, o += 2) {
    const v = ((rgba[i] >> 3) << 11) | ((rgba[i + 1] >> 2) << 5) | (rgba[i + 2] >> 3)
    out[o] = v >> 8
    out[o + 1] = v & 0xff
  }
  return out
}

/** Source rectangle that center-crops (w, h) to the target aspect ratio (camera-like framing). */
export function coverCrop(w: number, h: number, targetW: number, targetH: number) {
  const target = targetW / targetH
  if (w / h > target) {
    const cw = h * target
    return { sx: (w - cw) / 2, sy: 0, sw: cw, sh: h }
  }
  const ch = w / target
  return { sx: 0, sy: (h - ch) / 2, sw: w, sh: ch }
}

/** Draw any image/video into a frame of `spec` and return its raw bytes. */
export function toFrame(
  source: CanvasImageSource,
  srcW: number,
  srcH: number,
  spec: FrameSpec,
): { pixels: Uint8Array; preview: ImageData } {
  const canvas = document.createElement('canvas')
  canvas.width = spec.width
  canvas.height = spec.height
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) throw new Error('canvas 2d not available')
  ctx.imageSmoothingQuality = 'high'
  const { sx, sy, sw, sh } = coverCrop(srcW, srcH, spec.width, spec.height)
  ctx.drawImage(source, sx, sy, sw, sh, 0, 0, spec.width, spec.height)
  const img = ctx.getImageData(0, 0, spec.width, spec.height)
  const pixels = spec.format === 'gray8' ? rgbaToGray8(img.data) : rgbaToRgb565be(img.data)
  return { pixels, preview: framePreview(pixels, spec) }
}

/** What the backend will actually see (gray or RGB565-quantized), for display. */
export function framePreview(pixels: Uint8Array, spec: FrameSpec): ImageData {
  const rgba = new Uint8ClampedArray(spec.width * spec.height * 4)
  for (let p = 0; p < spec.width * spec.height; p++) {
    let r: number, g: number, b: number
    if (spec.format === 'gray8') {
      r = g = b = pixels[p]
    } else {
      const v = (pixels[p * 2] << 8) | pixels[p * 2 + 1]
      r = ((v >> 11) & 0x1f) << 3
      g = ((v >> 5) & 0x3f) << 2
      b = (v & 0x1f) << 3
    }
    rgba.set([r, g, b, 255], p * 4)
  }
  return new ImageData(rgba, spec.width, spec.height)
}
