import * as maplibregl from 'maplibre-gl'

export type MarkerKind = 'start' | 'mark' | 'finish'

interface PinState { onLand?: boolean; next?: boolean; done?: boolean }

/**
 * A numbered pin as plain HTML (no map fonts needed). MapLibre positions the outer element with a CSS transform,
 * so the outer element carries no visual transform of its own: the look and the hover effect live on the inner dot.
 */
export function pinElement(label: string, kind: MarkerKind, state: PinState = {}): HTMLDivElement {
  const el = document.createElement('div')
  el.appendChild(document.createElement('div')).className = 'pin__dot'
  updatePin(el, label, kind, state)
  return el
}

export function updatePin(el: HTMLElement, label: string, kind: MarkerKind, state: PinState) {
  // Toggle only our own classes: MapLibre adds its own ("maplibregl-marker") to this element and needs it to stay.
  el.classList.add('pin')
  for (const k of ['start', 'mark', 'finish']) el.classList.toggle(`pin--${k}`, k === kind)
  el.classList.toggle('pin--land', !!state.onLand)
  el.classList.toggle('pin--next', !!state.next)
  el.classList.toggle('pin--done', !!state.done)
  el.firstElementChild!.textContent = label
  el.title = state.onLand ? 'This point is on land' : ''
}

export function makeMarker(el: HTMLElement, lngLat: [number, number], draggable = false): maplibregl.Marker {
  return new maplibregl.Marker({ element: el, draggable }).setLngLat(lngLat)
}
