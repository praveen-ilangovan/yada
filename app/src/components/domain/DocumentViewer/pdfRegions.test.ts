import { describe, expect, it } from 'vitest'

// The shared fixture (tests/fixtures/pdf-regions): the backend checks that the parser stores these regions; here,
// PDF.js's own pages and viewports show them where the expected boxes, worked out by hand, say.
import pdf from '../../../../../tests/fixtures/pdf-regions/rotated-and-cropped.pdf?inline'
import expected from '../../../../../tests/fixtures/pdf-regions/expected.json'

import { destination, drawRegions, firstRegion, viewportBox, type Region } from './pdfRegions'

async function pages() {
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs')
  // PDF.js runs its worker's code in this thread when it finds it here (there are no workers in tests).
  ;(globalThis as { pdfjsWorker?: unknown }).pdfjsWorker = await import('pdfjs-dist/legacy/build/pdf.worker.mjs')
  const data = Uint8Array.from(atob(pdf.split(',')[1]), (character) => character.charCodeAt(0))
  const document = await pdfjs.getDocument({ data }).promise
  return Promise.all(expected.pages.map((page) => document.getPage(page.page + 1)))
}

describe('a PDF region, as PDF.js shows it', () => {
  it.each([1, 1.5])(
    'is where it is drawn on pages turned 0, 90, 180 and 270 degrees, and on an offset CropBox (scale %s)',
    async (scale) => {
      const shown = (await pages()).map((page, index) =>
        viewportBox(expected.pages[index].region, page.view, page.getViewport({ scale })),
      )

      shown.forEach((box, index) => {
        const want = expected.pages[index].shown
        expect([box.left, box.top, box.width, box.height]).toEqual(
          [want.left, want.top, want.width, want.height].map((value) => expect.closeTo(value * scale, 1)),
        )
      })
    },
  )

  it('starts at the first region in reading: the lowest page, then the topmost, then the leftmost', () => {
    const regions: Region[] = [
      [2, 10, 10, 20, 20],
      [1, 300, 400, 320, 420],
      [1, 50, 400, 60, 420],
      [1, 300, 100, 320, 120],
    ]
    expect(firstRegion(regions)).toEqual([1, 300, 100, 320, 120])
    expect(firstRegion([])).toBeUndefined()
  })

  it.each([
    [0, [150, 612.9]], // its top left
    [90, [150, 596.41]], // shown at the top left of a page turned 90 degrees: its unrotated bottom left
    [180, [306.1, 596.41]],
    [270, [306.1, 612.9]],
  ])('is scrolled to by the corner shown at its top left, in user space (turned %s degrees)', (rotation, [x, y]) => {
    const region = [4, 100, 127.1, 256.1, 143.59]
    expect(destination(region, [50, 100, 550, 740], rotation)).toEqual([null, { name: 'XYZ' }, x, expect.closeTo(y, 2), null])
  })

  it.each([
    [0, [150, 622.9]], // up the page as shown: user space's +y
    [90, [140, 596.41]], // a page turned 90 degrees shows its unrotated left as up
    [180, [306.1, 586.41]],
    [270, [316.1, 612.9]],
  ])('leaves a margin above it, up the page as shown (turned %s degrees)', (rotation, [x, y]) => {
    const region = [4, 100, 127.1, 256.1, 143.59]
    const [, , atX, atY] = destination(region, [50, 100, 550, 740], rotation, 10) as number[]
    expect([atX, atY]).toEqual([expect.closeTo(x, 2), expect.closeTo(y, 2)])
  })

  it('is drawn on its page in a layer of its own, replaced when drawn again, and none when there are none', () => {
    const page = document.createElement('div')
    page.append(document.createElement('canvas'))

    drawRegions(page, [{ left: 10, top: 20, width: 30, height: 40 }, { left: 1, top: 2, width: 3, height: 4 }])
    drawRegions(page, [{ left: 5, top: 6, width: 7, height: 8 }])

    const marks = [...page.querySelectorAll('[data-evidence]')] as HTMLElement[]
    expect(marks.map((mark) => [mark.style.left, mark.style.top, mark.style.width, mark.style.height])).toEqual([
      ['5px', '6px', '7px', '8px'],
    ])
    drawRegions(page, [])
    expect(page.querySelector('[data-evidence-layer]')).toBeNull()
    expect(page.querySelector('canvas')).not.toBeNull() // the page itself untouched
  })
})
