export type GarmentId = 'tee' | 'coat' | 'jeans' | 'dress'

const HOOK = 'M20 8 L20 5.6 Q20 3.9 21.4 3.1 Q22.8 2.2 22.2 0.9 Q21.4 -0.5 19.6 0.4'

/**
 * Line-art garments on hangers, drawn in a 40×44 box. Each hanger's
 * arms end on the garment's own shoulder seam (or waistband, or straps), so none pokes out.
 */
const GARMENTS: Record<GarmentId, { hanger: string; body: string }> = {
  tee: {
    hanger: `${HOOK} M20 8 L12 11.6 M20 8 L28 11.6`,
    body: 'M16.5 9.6 L6 14 L3.5 20 L9 22 L11 19.5 L11 40 L29 40 L29 19.5 L31 22 L36.5 20 L34 14 L23.5 9.6 Q20 12.6 16.5 9.6 Z',
  },
  coat: {
    hanger: `${HOOK} M20 8 L12 11.6 M20 8 L28 11.6`,
    body: 'M16.5 9.6 L7 13.6 L4.5 37 L10.5 37 L11.5 22 L11.5 42 L19.3 42 L20 16.5 L20.7 42 L28.5 42 L28.5 22 L29.5 37 L35.5 37 L33 13.6 L23.5 9.6 L20 16.5 Z',
  },
  jeans: {
    hanger: `${HOOK} M20 8 L20 10.5 M11.5 10.5 L28.5 10.5`,
    body: 'M11.5 10.5 L28.5 10.5 L30.5 42 L23 42 L20 21 L17 42 L9.5 42 Z M11.4 13.2 L28.6 13.2',
  },
  dress: {
    hanger: `${HOOK} M20 8 L15.5 10.3 M20 8 L24.5 10.3`,
    body: 'M15.5 10.3 L15.5 15.5 L13 21 L8 42 L32 42 L27 21 L24.5 15.5 L24.5 10.3 Q20 14.2 15.5 10.3 Z M13 21 Q20 23 27 21',
  },
}

export function GarmentIcon({ id, className, strokeWidth = 1.3, hanger = true }: {
  id: GarmentId
  className?: string
  strokeWidth?: number
  hanger?: boolean
}) {
  const { hanger: hangerPath, body } = GARMENTS[id]
  return (
    <svg viewBox="0 -1 40 45" className={className} fill="none" stroke="currentColor" strokeWidth={strokeWidth} strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
      {hanger && <path d={hangerPath} className="opacity-70" />}
      <path d={body} />
    </svg>
  )
}
