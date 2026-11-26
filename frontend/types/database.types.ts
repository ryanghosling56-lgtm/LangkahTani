// ============================================================
// LangkahTani - Database Types
// ============================================================

export interface Database {
  public: {
    Tables: {
      master_plants: {
        Row: {
          id: string
          name: string
          scientific_name: string | null
          category: string
          media_tanam: string[]
          estimated_budget_min: number
          estimated_budget_max: number
          luas_lahan_min: number
          luas_lahan_max: number
          difficulty: string
          growth_duration_days: number | null
          description: string | null
          care_tips: string | null
          image_url: string | null
          climate_tags: string[]
          elevation_tags: string[]
          is_active: boolean
          // [T30] Referensi ilustrasi per tahap (JSONB, nullable, default '{}').
          // Berisi mapping {stage: path} mis. {"semai": "/images/plants/x-semai.webp"}.
          // Path lokal/public atau URL - bukan blob/base64. Opsional di tipe ini
          // agar Insert (Omit<Row,...>) tetap kompatibel saat membuat tanaman.
          phase_images?: Record<string, string> | null
          created_at: string
        }
        Insert: Omit<MasterPlant, 'id' | 'created_at'>
        Update: Partial<Omit<MasterPlant, 'id' | 'created_at'>>
      }
      user_crops: {
        Row: {
          id: string
          user_id: string
          plant_id: string
          media_tanam: string
          luas_lahan: number
          budget: number
          latitude: number | null
          longitude: number | null
          location_name: string | null
          status: string
          planted_at: string | null
          paused_at: string | null
          paused_days: number
          plant_count: number | null
          notes: string | null
          created_at: string
        }
        Insert: Partial<Omit<UserCrop, 'id' | 'created_at'>>
        Update: Partial<Omit<UserCrop, 'id' | 'created_at'>>
      }
    }
  }
}

export type MasterPlant = Database['public']['Tables']['master_plants']['Row']
export type MasterPlantInsert = Database['public']['Tables']['master_plants']['Insert']
export type UserCrop = Database['public']['Tables']['user_crops']['Row']
export type UserCropInsert = Database['public']['Tables']['user_crops']['Insert']

// =====================
// Roadmap Types
// =====================
export interface RoadmapPhase {
  phase: number
  name: string
  start_day: number
  end_day: number
  duration_days: number
  tasks: string[]
  // Data per-tugas (paralel dengan tasks): alat & tips khusus setiap tugas.
  task_tools?: string[][]
  task_tips?: string[][]
  task_types?: string[]
  tips: string[]
  tools: string[]
}

export interface RoadmapData {
  plant_name: string
  total_duration_days: number
  phases: RoadmapPhase[]
  summary: string
  weather_note: string
  estimated_harvest: string
}

export interface CropRoadmap {
  id: string
  user_id: string
  crop_id: string
  roadmap_data: RoadmapData
  status: string
  created_at: string
  updated_at: string
}

// =====================
// Daily Tasks Types
// =====================
export interface DailyTask {
  id: string
  user_id: string
  crop_id: string
  roadmap_id: string
  day_number: number
  phase_number: number
  task_index: number
  task_text: string
  task_type: string
  knowledge_id: string | null
  tools: string[]
  tips: string[]
  is_completed: boolean
  completed_at: string | null
  skipped_by_weather: boolean
  skip_reason: string | null
  created_at: string
  updated_at: string
}

export interface DailyTaskInsert {
  user_id: string
  crop_id: string
  roadmap_id: string | null
  day_number: number
  phase_number: number
  task_index: number
  task_text: string
  task_type?: string
  knowledge_id?: string | null
  tools?: string[]
  tips?: string[]
  is_completed?: boolean
  skipped_by_weather?: boolean
  skip_reason?: string | null
}

// =====================
// Health Scan Types
// =====================
export interface HealthScan {
  id: string
  user_id: string
  crop_id: string | null
  image_url: string
  diagnosis: string
  confidence: number
  plant_health: 'healthy' | 'mild_issue' | 'moderate_issue' | 'severe_issue' | 'unknown'
  detected_issues: DetectedIssue[]
  recommendations: Recommendation[]
  raw_response: Record<string, any> | null
  model_used: string
  scan_duration_ms: number | null
  created_at: string
}

export interface DetectedIssue {
  issue: string
  severity: 'low' | 'medium' | 'high' | 'critical'
  description: string
}

export interface Recommendation {
  action: string
  priority: 'low' | 'medium' | 'high'
  description: string
  detail?: string
}

// =====================
// Weather Types
// =====================
export interface DailyWeather {
  date: string
  temperature_max: number
  temperature_min: number
  precipitation_sum: number
  precipitation_probability: number
  weather_code: number
  wind_speed_max: number
}

// Jendela hujan per jam (dari data hourly Open-Meteo)
export interface HourlyRainWindow {
  start: string // "HH:MM"
  end: string // "HH:MM"
  probability: number
  precipitation_mm: number
}

// [T26 cuaca] Kondisi cuaca SAAT INI (slot jam berjalan, Asia/Jakarta).
// TERPISAH dari DailyWeather — daily weather_code = kondisi DOMINAN
// seharian (bukan cuaca sekarang); memakainya untuk label/background
// widget membuat latar hujan tampil saat sedang tidak hujan.
export interface CurrentWeather {
  time: string // "HH:MM" slot jam berjalan
  temperature: number
  weather_code: number
  precipitation: number
  precipitation_probability: number
  is_day: boolean
}

export interface WeatherSummary {
  location: string
  latitude: number
  longitude: number
  avg_temperature: number
  total_precipitation: number
  rainy_days: number
  weather_condition: string
  daily: DailyWeather[]
  rain_windows_today?: HourlyRainWindow[]
  /** Kondisi saat ini; null bila data per jam tidak tersedia. */
  current?: CurrentWeather | null
}

// =====================
// Knowledge Article Types
// =====================
export interface KnowledgeArticle {
  id: string
  title: string
  summary: string
  content: string
  image_url: string | null
  category: KnowledgeCategory
  tags: string[]
  plant_id: string | null
  related_phase: string | null
  read_time_minutes: number
  difficulty: 'pemula' | 'menengah' | 'lanjut'
  is_featured: boolean
  status: 'published' | 'draft'
  created_at: string
  updated_at: string
}

export type KnowledgeCategory =
  | 'penanaman'
  | 'perawatan'
  | 'hama_penyakit'
  | 'pemupukan'
  | 'panen'
  | 'tips'

export interface KnowledgeCategoryConfig {
  label: string
  icon: string
  color: string
  bgColor: string
}

// =====================
// Knowledge Insight Types
// =====================
export interface DailyKnowledgeInsight {
  article: KnowledgeArticle
  reason: string
  relevance: 'high' | 'medium' | 'low'
}

// =====================
// User Profile Types
// =====================
export interface UserProfile {
  id: string
  user_id: string
  username: string | null
  full_name: string | null
  avatar_url: string | null
  phone: string | null
  location: string | null
  latitude: number | null
  longitude: number | null
  // Profil kebun (diisi saat onboarding, dipakai sebagai default Tambah Tanaman)
  media_tanam: string | null
  budget: number | null
  luas_lahan: number | null
  garden_latitude: number | null
  garden_longitude: number | null
  garden_location_name: string | null
  experience_level: string | null
  auth_provider: string | null
  email: string | null
  role: 'user' | 'admin'
  created_at: string
  updated_at: string
}

export interface UserProfileInsert {
  user_id: string
  username?: string | null
  full_name?: string | null
  avatar_url?: string | null
  phone?: string | null
  location?: string | null
  latitude?: number | null
  longitude?: number | null
  // Profil kebun
  media_tanam?: string | null
  budget?: number | null
  luas_lahan?: number | null
  garden_latitude?: number | null
  garden_longitude?: number | null
  garden_location_name?: string | null
  experience_level?: string | null
  auth_provider?: string | null
  email?: string | null
}

export type UserProfileUpdate = Partial<UserProfileInsert>

// =====================
// Task Knowledge Link Types
// =====================
export interface TaskKnowledgeLink {
  taskText: string
  article: KnowledgeArticle
  linkLabel: string
}
