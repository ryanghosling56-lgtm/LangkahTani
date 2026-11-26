/**
 * LangkahTani - Tipe data Visualisasi Pertumbuhan Tanaman (T30)
 * ============================================================
 * Cerminan kontrak endpoint /api/v1/plants/{crop_id}/growth di backend
 * (backend/app/schemas/growth.py).
 *
 * PENTING: semua metrik bertipe `| null`. `null` berarti BELUM DICATAT -
 * nilainya berbeda dari 0. Jangan pernah mengganti null dengan 0 supaya
 * "belum dicatat" tidak berubah jadi "tercatat nol".
 */

import type { GrowthStage, RoadmapPhaseLike } from '~/utils/plantPhases'

export type PhaseSource = 'system_estimate' | 'user_confirmed'
export type CanopyMeasureType = 'canopy_width' | 'stem_diameter'

export interface GrowthLog {
  id: string
  user_crop_id: string
  recorded_at: string | null
  observed_on?: string | null

  phase_number: number | null
  phase_name: string | null
  phase_source: PhaseSource | null

  height_cm: number | null
  leaf_count: number | null
  canopy_width_cm: number | null
  canopy_measure_type: CanopyMeasureType | null

  watering_volume_ml: number | null
  watering_frequency: string | null
  fertilizer_type: string | null
  fertilizer_dose: string | null

  condition_status: string | null
  leaf_color: string | null
  symptoms: string | null
  description: string | null

  photo_url: string | null
  illustration_path: string | null

  created_at?: string | null
  updated_at?: string | null
}

/** Payload POST growth-logs. Field yang tidak dikirim = belum dicatat. */
export interface GrowthLogInput {
  recorded_at?: string | null
  height_cm?: number | null
  leaf_count?: number | null
  canopy_width_cm?: number | null
  canopy_measure_type?: CanopyMeasureType | null
  watering_volume_ml?: number | null
  watering_frequency?: string | null
  fertilizer_type?: string | null
  fertilizer_dose?: string | null
  condition_status?: string | null
  leaf_color?: string | null
  symptoms?: string | null
  description?: string | null
  photo_url?: string | null
  confirm_phase?: boolean
}

export interface GrowthMetrics {
  height_cm?: number | null
  leaf_count?: number | null
  canopy_width_cm?: number | null
  canopy_measure_type?: string | null
  height_delta_cm?: number | null
  leaf_count_delta?: number | null
  canopy_width_delta_cm?: number | null
  watering_volume_ml?: number | null
  watering_frequency?: string | null
  fertilizer_type?: string | null
  fertilizer_dose?: string | null
  condition_status?: string | null
  leaf_color?: string | null
  symptoms?: string | null
  recorded_field_count?: number
  measured_fields?: Record<string, number>
  log_count?: number
  first_recorded_at?: string | null
  latest_recorded_at?: string | null
}

export interface PlantGrowthPhase extends RoadmapPhaseLike {
  tips: string[]
  tasks: string[]
}

/** Respons agregat untuk kartu tanaman DAN modal detail (sumber tunggal). */
export interface PlantGrowth {
  plant_id: string
  plant_name: string
  scientific_name: string | null

  planting_date: string | null
  media_tanam: string | null
  location_name: string | null
  location_kind: 'indoor' | 'outdoor' | 'unknown'
  crop_status: string | null

  current_phase: number | null
  current_phase_name: string | null
  phase_source: PhaseSource
  phase_description: string | null
  estimated_phase: number | null
  estimated_phase_name: string | null
  estimated_phase_differs: boolean
  phase_confirmed_at: string | null

  age_days: number
  progress_percent: number | null
  remaining_days: number | null
  total_duration_days: number | null

  phases: PlantGrowthPhase[]

  latest_log: GrowthLog | null
  metrics: GrowthMetrics
  growth_logs: GrowthLog[]
  growth_log_total: number
  has_measurements: boolean
  phase_images: Record<string, string>
}

export interface PhaseEvent {
  id: string
  user_crop_id: string
  from_phase_number: number | null
  to_phase_number: number | null
  to_phase_name: string | null
  estimated_phase_number: number | null
  action: 'confirmed' | 'corrected' | 'reset_to_estimate' | 'auto_observed'
  source: PhaseSource | null
  note: string | null
  created_at: string | null
}

/** Tahap visual yang sedang ditampilkan (aktif ATAU dari riwayat). */
export interface StageView {
  stage: GrowthStage
  /** null = sedang melihat catatan riwayat (bukan fase aktif). */
  logId: string | null
  /** true = tampilan ini berasal dari riwayat, bukan fase aktif. */
  isHistory: boolean
}

// ============================================================
// Analisis Tanaman (AI Vision) — riwayat terpisah dari growth_logs
// ============================================================
export type AnalysisCondition =
  | 'healthy'
  | 'mild_issue'
  | 'moderate_issue'
  | 'severe_issue'
  | 'uncertain'

export type AnalysisPhotoQuality = 'good' | 'acceptable' | 'poor'

export interface AnalysisIssue {
  name: string
  kind: 'hama' | 'penyakit' | 'defisiensi' | 'lainnya'
  visual_signs: string[]
  likelihood: 'low' | 'medium' | 'high'
}

export interface AnalysisRecommendation {
  action: string
  priority: 'high' | 'medium' | 'low'
  description: string | null
}

export interface AnalysisVisualFindings {
  leaves: string | null
  stem: string | null
  flowers_fruits: string | null
  other: string[]
}

/** Struktur hasil AI (disimpan utuh sebagai JSONB di kolom `result`). */
export interface PlantAnalysisResult {
  photo_quality: AnalysisPhotoQuality
  confidence: number
  headline: string
  plant_detected: {
    name: string | null
    matches_selected_crop: 'yes' | 'partial' | 'no' | 'uncertain'
    note: string | null
  }
  overall_condition: AnalysisCondition
  visual_findings: AnalysisVisualFindings
  issues: AnalysisIssue[]
  phase_estimate: {
    phase_name: string | null
    visual_signs: string[]
  }
  recommendations: AnalysisRecommendation[]
  limitations: string[]
  needs_better_photo: boolean
  analysis_duration_ms: number
  model_used: string
}

/** Satu entri riwayat Analisis Tanaman (tabel growth_analyses). */
export interface PlantAnalysis {
  id: string
  user_crop_id: string
  photo_url: string
  headline: string | null
  overall_condition: AnalysisCondition | null
  confidence: number | null
  photo_quality: AnalysisPhotoQuality | null
  needs_better_photo: boolean
  phase_estimate_name: string | null
  plant_detected_name: string | null
  result: PlantAnalysisResult
  model_used: string | null
  analysis_duration_ms: number | null
  is_confirmed: boolean
  confirmed_at: string | null
  user_note: string | null
  created_at: string | null
  updated_at: string | null
}
