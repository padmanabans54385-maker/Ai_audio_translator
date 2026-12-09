export interface UserProfile {
  id: number;
  name: string;
  email: string;
  storage_quota_bytes: number;
  storage_used_bytes: number;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserProfile;
}

export interface LanguageEntry {
  code: string;
  name: string;
  translation_available: boolean;
  speech_recognition_available: boolean;
  voice_generation_available: boolean;
  voice_cloning_available: boolean;
  validation_status: string;
  notes?: string | null;
}

export interface SupportedPairsResponse {
  allow_auto_detect_source: boolean;
  source_languages: LanguageEntry[];
  target_languages: LanguageEntry[];
  translation_only_languages: LanguageEntry[];
}

export interface LanguagePairValidation {
  source_language: string;
  target_language: string;
  is_supported: boolean;
  reason?: string | null;
}

export interface VideoMetadata {
  id: number;
  user_id: number;
  original_filename: string | null;
  mime_type: string | null;
  duration: number | null;
  file_size: number;
  status: string;
  created_at: string;
}

export interface DubbingJob {
  id: number;
  video_id: number;
  user_id: number;
  source_language: string | null;
  target_language: string;
  status: string;
  progress: number;
  current_step: string | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
  video_filename: string | null;
}

export interface DashboardSummary {
  total_videos_processed: number;
  completed_dubbing_jobs: number;
  processing_jobs: number;
  storage_used_bytes: number;
  storage_quota_bytes: number;
  available_storage_bytes: number;
  recent_jobs: DubbingJob[];
}

export interface ExtractedAudioInfo {
  job_id: number;
  available: boolean;
  duration: number | null;
  original_sample_rate: number | null;
  original_channels: number | null;
  asr_sample_rate: number | null;
  asr_channels: number | null;
  peak_dbfs: number | null;
  rms_dbfs: number | null;
  is_silent: boolean | null;
}

export interface SpeechSegment {
  id: number;
  job_id: number;
  speaker_id: number;
  speaker_label: string;
  segment_index: number;
  start_time: number;
  end_time: number;
  original_text: string;
  confidence: number | null;
  is_edited: boolean;
}

export interface TranscriptData {
  job_id: number;
  source_language: string | null;
  status: string;
  segments: SpeechSegment[];
  total_segments: number;
}

export interface SpeakerProfile {
  id: number;
  job_id: number;
  speaker_label: string;
  speaker_name: string | null;
  has_reference_audio: boolean;
  segment_count: number;
  consent_status: "pending" | "authorized" | "revoked" | string;
  consent_declaration: string | null;
  consent_timestamp: string | null;
  created_at: string;
}

export interface SpeakersListData {
  job_id: number;
  speakers: SpeakerProfile[];
  total: number;
}
