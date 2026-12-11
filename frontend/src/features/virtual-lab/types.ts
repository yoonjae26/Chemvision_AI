export interface LabSubstance {
  formula: string
  kind: 'acid' | 'base' | 'salt' | 'solid' | 'metal' | 'water'
  state: 'aq' | 's' | 'l'
  name: string
  color: string | null
  hazard: string | null
}

export interface LabObservation {
  kind: 'precipitate' | 'gas' | 'heat' | 'dissolve' | 'deposit' | 'color'
  text: string
  formula?: string
  color?: string | null
  slight?: boolean
  test?: string
}

export interface LabInput { formula: string; volume_ml?: number; concentration?: number; mass_g?: number; molar_mass?: number; moles?: number }
export interface LabProduct { formula: string; moles: number; mass_g: number; state: 'solid' | 'gas' | 'aq'; volume_ml?: number; concentration?: number }

export interface LabResult {
  a: string
  b: string
  reaction: boolean
  types: string[]
  equation: string | null
  net_ionic: string[]
  observations: LabObservation[]
  explanation: string[]
  safety: string[]
  solution_color: string | null
  verified_by: string
  quantities: {
    inputs: { a?: LabInput; b?: LabInput }
    steps: string[]
    products: LabProduct[]
    excess: { formula: string; moles: number; detail: string }[]
    limiting: string | null
    ph: number | null
    total_volume_ml: number
  }
}
