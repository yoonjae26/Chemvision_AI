import type { Language, Level } from '../../types'

export type SlideType = 'title' | 'learning_objectives' | 'concept' | 'formula' | 'molecular_structure' | 'reaction'
  | 'comparison' | 'diagram' | 'example' | 'exercise' | 'quiz' | 'summary' | 'references'
export type ThemeId = 'modern_science' | 'academic_classroom' | 'dark_laboratory'

export interface SlideContent {
  slide_number: number
  type: SlideType
  title: string
  subtitle?: string | null
  bullet_points: string[]
  body?: string | null
  formula?: string | null
  equation?: string | null
  comparison?: { headers: string[]; rows: string[][] } | null
  example?: { problem: string; steps: string[]; answer: string; engine_verified: boolean } | null
  quiz: { question: string; options: string[]; answer_index: number; explanation: string }[]
  references: { source_id: string; title: string; url?: string | null; license?: string | null }[]
  visual: { type: string; asset_id?: string | null }
  speaker_notes: string
}

export interface SlideRow {
  id: string
  slide_number: number
  slide_type: SlideType
  title: string
  content: SlideContent
  speaker_notes: string
  asset_ids: string[]
  regenerable: boolean
}

export interface Job {
  id: string
  job_type: string
  status: 'queued' | 'running' | 'completed' | 'failed'
  progress: number
  stage: string
  error_message: string | null
}

export interface OutlineItem { type: SlideType; title: string; focus?: string | null }
export interface Outline {
  title: string
  topic_id: string
  language: Language
  education_level: Level
  duration_minutes: number
  objectives: string[]
  items: OutlineItem[]
}

export interface PresentationSummary {
  id: string
  title: string
  topic: string
  language: Language
  education_level: Level
  duration_minutes: number
  slide_count: number
  theme: ThemeId
  status: string
  current_version: number
  file_size: number | null
  model_version: string | null
  download_ready: boolean
  filename: string
  created_at: string
  job: Job | null
}

export interface PresentationFull extends PresentationSummary {
  config: Record<string, unknown>
  outline: Outline
  slides: SlideRow[]
  validation: {
    ok?: boolean
    errors?: string[]
    warnings?: string[]
    stats?: Record<string, number | null>
    previews?: { ok: boolean; reason: string | null; count: number; renderer?: string }
  }
  versions: { version_number: number; file_size: number; note: string; created_at: string; valid: boolean }[]
}

export interface ThemeOption { id: ThemeId; label: string; background: string; accent: string; title: string; text: string; surface: string }
