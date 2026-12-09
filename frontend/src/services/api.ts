import axios from "axios";
import type {
  AuthTokenResponse,
  DashboardSummary,
  DubbingJob,
  ExtractedAudioInfo,
  LanguageEntry,
  LanguagePairValidation,
  SpeakerProfile,
  SpeakersListData,
  SpeechSegment,
  SupportedPairsResponse,
  TranscriptData,
  UserProfile,
  VideoMetadata,
} from "../types/api";
import type { HealthStatus } from "../types/health";

export const TOKEN_STORAGE_KEY = "dubstudio_access_token";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_STORAGE_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function extractApiError(error: unknown, fallback = "Request failed."): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (error.message) {
      return error.message;
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}

export async function fetchHealthStatus(): Promise<HealthStatus> {
  const response = await apiClient.get<HealthStatus>("/api/health");
  return response.data;
}

export async function registerUser(payload: {
  name: string;
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  const response = await apiClient.post<AuthTokenResponse>("/api/auth/register", payload);
  return response.data;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthTokenResponse> {
  const response = await apiClient.post<AuthTokenResponse>("/api/auth/login", payload);
  return response.data;
}

export async function logoutUser(): Promise<void> {
  await apiClient.post("/api/auth/logout");
}

export async function fetchCurrentUser(): Promise<UserProfile> {
  const response = await apiClient.get<UserProfile>("/api/auth/me");
  return response.data;
}

export async function updateCurrentUser(payload: { name: string }): Promise<UserProfile> {
  const response = await apiClient.patch<UserProfile>("/api/auth/me", payload);
  return response.data;
}

export async function deleteCurrentUser(): Promise<void> {
  await apiClient.delete("/api/auth/me");
}

export async function fetchLanguages(): Promise<LanguageEntry[]> {
  const response = await apiClient.get<{ languages: LanguageEntry[]; total: number }>(
    "/api/languages"
  );
  return response.data.languages;
}

export async function fetchSupportedPairs(): Promise<SupportedPairsResponse> {
  const response = await apiClient.get<SupportedPairsResponse>(
    "/api/languages/supported-pairs"
  );
  return response.data;
}

export async function validateLanguagePair(
  sourceLanguage: string,
  targetLanguage: string
): Promise<LanguagePairValidation> {
  const response = await apiClient.get<LanguagePairValidation>(
    "/api/languages/validate-pair",
    {
      params: {
        source_language: sourceLanguage,
        target_language: targetLanguage,
      },
    }
  );
  return response.data;
}

export async function uploadVideo(
  file: File,
  onProgress?: (percent: number) => void
): Promise<VideoMetadata> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await apiClient.post<VideoMetadata>("/api/videos/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 0,
    onUploadProgress: (progressEvent) => {
      if (progressEvent.total && onProgress) {
        const pct = Math.min(
          100,
          Math.round((progressEvent.loaded * 100) / progressEvent.total)
        );
        onProgress(pct);
      }
    },
  });
  return response.data;
}

export async function fetchVideos(): Promise<VideoMetadata[]> {
  const response = await apiClient.get<{ videos: VideoMetadata[]; total: number }>(
    "/api/videos"
  );
  return response.data.videos;
}

export async function deleteVideo(videoId: number): Promise<void> {
  await apiClient.delete(`/api/videos/${videoId}`);
}

export async function fetchVideoBlobUrl(videoId: number): Promise<string> {
  const response = await apiClient.get<Blob>(`/api/videos/${videoId}/stream`, {
    responseType: "blob",
  });
  return URL.createObjectURL(response.data);
}

export async function fetchDashboardSummary(): Promise<DashboardSummary> {
  const response = await apiClient.get<DashboardSummary>("/api/dashboard/summary");
  return response.data;
}

export async function listDubbingJobs(): Promise<DubbingJob[]> {
  const response = await apiClient.get<{ jobs: DubbingJob[]; total: number }>("/api/dubbing");
  return response.data.jobs;
}

export async function startDubbingJob(payload: {
  video_id: number;
  source_language: string;
  target_language: string;
}): Promise<DubbingJob> {
  const response = await apiClient.post<DubbingJob>("/api/dubbing/start", payload);
  return response.data;
}

export async function cancelDubbingJob(jobId: number): Promise<DubbingJob> {
  const response = await apiClient.post<DubbingJob>(`/api/dubbing/${jobId}/cancel`);
  return response.data;
}

export async function retryDubbingJob(jobId: number): Promise<DubbingJob> {
  const response = await apiClient.post<DubbingJob>(`/api/dubbing/${jobId}/retry`);
  return response.data;
}

export async function fetchDubbingStatus(jobId: number): Promise<DubbingJob> {
  const response = await apiClient.get<DubbingJob>(`/api/dubbing/${jobId}/status`);
  return response.data;
}

export async function fetchExtractedAudioInfo(
  jobId: number
): Promise<ExtractedAudioInfo> {
  const response = await apiClient.get<ExtractedAudioInfo>(
    `/api/dubbing/${jobId}/extracted-audio`
  );
  return response.data;
}

export async function fetchExtractedAudioBlobUrl(
  jobId: number,
  variant: "original" | "asr" = "original"
): Promise<string> {
  const response = await apiClient.get<Blob>(
    `/api/dubbing/${jobId}/extracted-audio/stream`,
    {
      params: { variant },
      responseType: "blob",
    }
  );
  return URL.createObjectURL(response.data);
}

export async function startTranscription(jobId: number): Promise<DubbingJob> {
  const response = await apiClient.post<DubbingJob>(`/api/dubbing/${jobId}/transcribe`);
  return response.data;
}

export async function fetchTranscript(jobId: number): Promise<TranscriptData> {
  const response = await apiClient.get<TranscriptData>(`/api/dubbing/${jobId}/transcript`);
  return response.data;
}

export async function updateSpeechSegment(
  segmentId: number,
  payload: {
    original_text?: string;
    start_time?: number;
    end_time?: number;
    speaker_id?: number;
  }
): Promise<SpeechSegment> {
  const response = await apiClient.patch<SpeechSegment>(
    `/api/segments/${segmentId}`,
    payload
  );
  return response.data;
}

export async function startDiarization(jobId: number): Promise<DubbingJob> {
  const response = await apiClient.post<DubbingJob>(`/api/dubbing/${jobId}/diarize`);
  return response.data;
}

export async function fetchSpeakers(jobId: number): Promise<SpeakersListData> {
  const response = await apiClient.get<SpeakersListData>(`/api/dubbing/${jobId}/speakers`);
  return response.data;
}

export async function updateSpeakerProfile(
  speakerId: number,
  payload: {
    speaker_name?: string;
    consent_status?: "pending" | "authorized" | "revoked";
    consent_declaration?: string;
  }
): Promise<SpeakerProfile> {
  const response = await apiClient.patch<SpeakerProfile>(
    `/api/speakers/${speakerId}`,
    payload
  );
  return response.data;
}

export async function uploadSpeakerReferenceAudio(
  speakerId: number,
  file: File,
  consentConfirmed: boolean,
  consentDeclaration: string
): Promise<SpeakerProfile> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("consent_confirmed", String(consentConfirmed));
  formData.append("consent_declaration", consentDeclaration);

  const response = await apiClient.post<SpeakerProfile>(
    `/api/speakers/${speakerId}/reference-audio`,
    formData,
    { headers: { "Content-Type": "multipart/form-data" } }
  );
  return response.data;
}

export async function deleteSpeakerReferenceAudio(
  speakerId: number
): Promise<SpeakerProfile> {
  const response = await apiClient.delete<SpeakerProfile>(
    `/api/speakers/${speakerId}/reference-audio`
  );
  return response.data;
}

export async function fetchSpeakerSampleBlobUrl(speakerId: number): Promise<string> {
  const response = await apiClient.get<Blob>(`/api/speakers/${speakerId}/sample`, {
    responseType: "blob",
  });
  return URL.createObjectURL(response.data);
}

export async function mergeSpeakers(
  jobId: number,
  sourceSpeakerId: number,
  targetSpeakerId: number
): Promise<SpeakersListData> {
  const response = await apiClient.post<SpeakersListData>(
    `/api/dubbing/${jobId}/speakers/merge`,
    {
      source_speaker_id: sourceSpeakerId,
      target_speaker_id: targetSpeakerId,
    }
  );
  return response.data;
}

export async function splitSpeaker(
  jobId: number,
  sourceSpeakerId: number,
  segmentIds: number[],
  newSpeakerName?: string
): Promise<SpeakersListData> {
  const response = await apiClient.post<SpeakersListData>(
    `/api/dubbing/${jobId}/speakers/split`,
    {
      source_speaker_id: sourceSpeakerId,
      segment_ids: segmentIds,
      new_speaker_name: newSpeakerName || undefined,
    }
  );
  return response.data;
}
