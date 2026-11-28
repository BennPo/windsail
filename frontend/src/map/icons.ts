import type * as maplibregl from 'maplibre-gl'

/** Top-down boat, bow up (north). Drawn here so each side can be coloured; the same shape as /boats/*.svg. */
function boatSvg(fill: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="56" height="112" viewBox="0 0 64 128">
  <path d="M32 4 C44 26 51 52 49 84 C48 100 42 116 38 124 L26 124 C22 116 16 100 15 84 C13 52 20 26 32 4 Z" fill="${fill}" stroke="#0a2f5f" stroke-width="4" stroke-linejoin="round"/>
  <path d="M32 18 C40 36 44 54 43 78 C42 92 38 104 35 112 L29 112 C26 104 22 92 21 78 C20 54 24 36 32 18 Z" fill="#000" fill-opacity="0.14"/>
  <rect x="29.5" y="46" width="5" height="46" rx="2.5" fill="#0a2f5f"/>
</svg>`
}

export const BOAT_ICONS: Record<string, string> = { player: '#ff7a1a', computer: '#f7f4ea' }

async function toImage(svg: string): Promise<HTMLImageElement> {
  const image = new Image()
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
  await image.decode()
  return image
}

/** Register one map image per boat name ("player", "computer"), shown at 28 x 56 px. */
export async function addBoatIcons(map: maplibregl.Map): Promise<void> {
  for (const [name, fill] of Object.entries(BOAT_ICONS)) {
    if (!map.hasImage(name)) map.addImage(name, await toImage(boatSvg(fill)), { pixelRatio: 2 })
  }
}
