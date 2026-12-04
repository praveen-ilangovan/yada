// Where a PDF block is on a page as PDF.js shows it. Regions are stored as [page, x0, y0, x1, y1] (ADR 0014): points in
// the page's unrotated space, from the top left of its CropBox, y down. PDF.js gives each page its box (`view`: the
// CropBox in PDF user space, y up) and a viewport (its scale and rotation), so a region converts with nothing more:
// offset by the box's origin and flip y into user space, then let the viewport scale and turn it.

/** A stored region: page (from 0), then x0, y0, x1, y1. */
export type Region = readonly number[]

/** What converting needs of a PDF.js viewport (its scale and rotation, applied to a point in user space). */
export interface Viewport {
  convertToViewportPoint(x: number, y: number): number[]
}

/** A box in a page's element, in CSS pixels from its top left. */
export interface PixelBox {
  left: number
  top: number
  width: number
  height: number
}

/** Region `region` on a page whose box is `view` ([x0, y0, x1, y1] in user space), as `viewport` shows it: its two
 * opposite corners converted (pages turn by right angles, so the box they span is the region's). */
export function viewportBox(region: Region, view: readonly number[], viewport: Viewport): PixelBox {
  const [, x0, y0, x1, y1] = region
  const [left, , , top] = view
  const [a, b] = viewport.convertToViewportPoint(left + x0, top - y0)
  const [c, d] = viewport.convertToViewportPoint(left + x1, top - y1)
  return { left: Math.min(a, c), top: Math.min(b, d), width: Math.abs(c - a), height: Math.abs(d - b) }
}

/** The first of `regions` in reading the document: the lowest page, then the topmost, then the leftmost. */
export function firstRegion(regions: readonly Region[]): Region | undefined {
  return [...regions].sort((p, q) => p[0] - q[0] || p[2] - q[2] || p[1] - q[1])[0]
}

/** Where to scroll to show `region` on a page whose box is `view`, turned `rotation` degrees clockwise: a PDF.js XYZ
 * destination at the region's corner that the turned page shows at its top left, `margin` points above it as the page
 * is shown (so what comes before it is in view; at the document's end, the viewer stops short, the region in view). */
export function destination(region: Region, view: readonly number[], rotation = 0, margin = 0): unknown[] {
  const [, x0, y0, x1, y1] = region
  // In the region's own space (unrotated, y down): the corner shown at the top left, and the way the page shows as up.
  const [x, y, upX, upY] =
    ({ 90: [x0, y1, -1, 0], 180: [x1, y1, 0, 1], 270: [x1, y0, 1, 0] } as Record<number, number[]>)[rotation % 360] ??
    [x0, y0, 0, -1]
  return [null, { name: 'XYZ' }, view[0] + x + upX * margin, view[3] - (y + upY * margin), null]
}

/** The attribute marking a page's layer of highlights. */
const LAYER = 'data-evidence-layer'

/** Draws `boxes` on the page element `page` as marked elements (`data-evidence`) in a layer of their own, replacing
 * any it drew before; no layer when there are none. */
export function drawRegions(page: HTMLElement, boxes: readonly PixelBox[]): void {
  page.querySelector(`:scope > [${LAYER}]`)?.remove()
  if (boxes.length === 0) return
  const layer = page.ownerDocument.createElement('div')
  layer.setAttribute(LAYER, '')
  // No z-index: that would make the layer a stacking context of its own, and a mark's blending (the container's style)
  // would then blend with the empty layer, not with the page drawn beneath it. Last in the page, it is drawn on top.
  layer.style.cssText = 'position:absolute;inset:0;pointer-events:none'
  for (const box of boxes) {
    const mark = page.ownerDocument.createElement('div')
    mark.setAttribute('data-evidence', '')
    mark.style.cssText = `position:absolute;left:${box.left}px;top:${box.top}px;width:${box.width}px;height:${box.height}px`
    layer.append(mark)
  }
  page.append(layer)
}
