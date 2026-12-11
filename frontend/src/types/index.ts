export type Language = 'ko' | 'vi' | 'en'
export type Level = 'middle_school' | 'high_school' | 'university'
export type Role = 'student' | 'teacher' | 'institution_admin'
export type L10n = Record<Language, string>

export interface User {
  id: string
  email: string
  display_name: string
  role: Role
  preferred_language: Language
  educational_level: Level
  organization: { id: string; name: string; join_code: string | null; subscription_plan: string } | null
}

export interface Element {
  atomic_number: number
  symbol: string
  name: L10n
  atomic_mass: number
  atomic_mass_is_estimate: boolean
  category: string
  period: number
  group: number | null
  block: string
  electron_configuration: string
  electron_configuration_full: string
  shells: number[]
  mass_number_common: number | null
  oxidation_states: number[]
  phase_stp: string
  density_g_cm3: number | null
  melting_point_k: number | null
  boiling_point_k: number | null
  electronegativity_pauling: number | null
  discovery: { year: number | null; ancient: boolean; by: string | null }
  chemical_properties: L10n
  atomic_model?: {
    protons: number; neutrons: number; electrons: number; mass_number: number; shells: number[]; note: string; isotope_note: string
  }
}

export interface Step {
  key: string
  description: string
  expression: string
  value: number | null
  display: string | null
  unit: string
  params: Record<string, string | number>
}

export interface CalcResult {
  calculation_type: string
  formula?: string
  formula_used: string
  inputs: Record<string, unknown>
  result: { value: number; unit: string; display: string }
  steps: Step[]
  rounding_policy: string
  warnings: { key: string; message: string; params: Record<string, string> }[]
  molar_mass_g_mol?: number
  moles?: number
  particles?: number
  mass_g?: number
  contributions?: { symbol: string; count: number; atomic_mass: number; subtotal: number; mass_percent: number; name: L10n }[]
  [k: string]: unknown
}

export interface MoleculeSummary {
  id: string
  formula: string
  name: L10n
  description: L10n
  pubchem_cid: number | null
  smiles: string
  structure_type: string
  molecular_weight: number
  atom_count: number
}

export interface Atom3D { element: string; x: number; y: number; z: number; charge?: number }
export interface Bond3D { a: number; b: number; order: number; ionic?: boolean }
export interface Structure {
  id: string; formula: string; atoms: Atom3D[]; bonds: Bond3D[]; structure_type: string; structure_note: string
  source: { name: string; url?: string; license: string }
}

export interface Reaction {
  id: string; type: string; equation: string; name: L10n; conditions: L10n; explanation: L10n; validation_status: string
}

export interface BalanceResult {
  input: string
  balanced_equation: string
  reactants: { formula: string; coefficient: number }[]
  products: { formula: string; coefficient: number }[]
  atom_balance: { element: string; left: number; right: number }[]
  given_coefficients_balanced: boolean
  classification: { type: string; method: string; reaction_id?: string }
  library_reaction: Reaction | null
  validity: { mathematically_balanced: boolean; chemically_verified: boolean; verification_source: string | null; note: string }
  steps: { key: string; description: string; expression: string }[]
}

export interface MCQ {
  question: string
  options: string[]
  answer_index?: number
  explanation?: string
  difficulty?: string
  misconception_tag?: string
  topic?: string
  kind?: string
}

export interface TutorStructured {
  short_explanation: string
  scientific_concept: string
  example: string
  formula: string
  steps: string[]
  common_misunderstanding: string
  follow_up_question: string
  analogies: string[]
  uncertainty: string | null
  related_topics: string[]
}

export interface TutorResponse {
  answer: string
  structured: TutorStructured
  language: Language
  intent: string
  calculation: (CalcResult & { error?: { code: string; message: string } }) | null
  sources: { type: string; id: string; title: string; note?: string; citation?: string; page?: number | null; url?: string | null; license?: string }[]
  related_topics: string[]
  simulation: string | null
  mode: 'llm' | 'offline' | 'guard'
  model: string | null
  latency_ms: number | null
  validation_issues: string[]
  conversation_id: string
  message_id?: string
  tool_calls?: { tool: string; ok: boolean; result_summary?: string; engine_version?: string }[]
  retrieval?: { method: string; reliable: boolean; evidence_count: number }
}

export interface LessonContent {
  lesson_title: string
  learning_objectives: string[]
  prerequisite_knowledge: string[]
  introduction: string
  core_concepts: { title: string; explanation: string }[]
  scientific_explanations: string[]
  visualizations: { simulation: string; purpose: string; parameters: Record<string, unknown> }[]
  interactive_activities: { title: string; description: string; duration_minutes: number }[]
  assessment_questions: MCQ[]
  answer_key: string[]
  misconceptions: string[]
  teacher_notes: string
  _meta?: { duration_minutes: number; mode: string; topic_id: string | null; edited?: boolean }
}

export interface Lesson {
  id: string; topic: string; educational_level: Level; language: Language; status: string
  content: LessonContent; model: string | null; created_at: string; updated_at: string | null; mode?: string
}

export interface Quiz {
  id: string; topic: string; title: string; language: Language; educational_level: Level
  questions: MCQ[]; answer_key: { index: number; answer_index: number; explanation: string }[]
  model: string | null; created_at: string; mode?: string
}

export interface Classroom {
  id: string; name: string; educational_level: Level; subject: string; join_code: string | null
  teacher: string | null; student_count: number; created_at: string
  students?: { id: string; display_name: string; email: string }[]
  assignments?: AssignmentSummary[]
}

export interface AssignmentSummary {
  id: string; title: string; description: string; due_date: string | null; question_count: number; created_at: string
  submission?: { score: number; submitted_at: string } | null
  submissions?: number
}

export interface Feedback {
  index: number; correct: boolean; given: number | null; answer_index: number; explanation: string; topic: string
  misconception_tag: string | null
}

export interface Topic { id: string; title: string; simulation: string | null }
