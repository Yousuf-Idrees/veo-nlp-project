import { describe, expect, it } from 'vitest'
import { coverCrop, rgbaToGray8, rgbaToRgb565be } from './frame'

const px = (...rgb: number[][]) => new Uint8ClampedArray(rgb.flatMap(([r, g, b]) => [r, g, b, 255]))

describe('rgbaToRgb565be', () => {
  it('matches the backend test vectors (backend/app/tests/test_image_processing.py)', () => {
    const out = rgbaToRgb565be(px([255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255], [0, 0, 0]))
    const hex = Array.from(out, (b) => b.toString(16).padStart(2, '0')).join('')
    expect(hex).toBe('f800' + '07e0' + '001f' + 'ffff' + '0000')
  })
})

describe('rgbaToGray8', () => {
  it('uses luminance weights (white 255, black 0, green brighter than blue)', () => {
    const [w, k, g, b] = rgbaToGray8(px([255, 255, 255], [0, 0, 0], [0, 255, 0], [0, 0, 255]))
    expect([w, k]).toEqual([255, 0])
    expect(g).toBe(150) // 0.587 * 255
    expect(b).toBe(29) // 0.114 * 255
  })

  it('produces one byte per pixel', () => {
    expect(rgbaToGray8(new Uint8ClampedArray(320 * 240 * 4)).length).toBe(76800)
  })
})

describe('coverCrop', () => {
  it('crops wide images to 4:3 from the center', () => {
    expect(coverCrop(1600, 900, 320, 240)).toEqual({ sx: 200, sy: 0, sw: 1200, sh: 900 })
  })
  it('crops tall images to 4:3 from the center', () => {
    expect(coverCrop(900, 1600, 320, 240)).toEqual({ sx: 0, sy: 462.5, sw: 900, sh: 675 })
  })
  it('keeps 4:3 images whole', () => {
    expect(coverCrop(1280, 960, 320, 240)).toEqual({ sx: 0, sy: 0, sw: 1280, sh: 960 })
  })
})
