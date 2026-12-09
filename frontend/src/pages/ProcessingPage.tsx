import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Activity,
  AlertCircle,
  ArrowLeft,
  AudioLines,
  FileText,
  Loader2,
  Mic,
  RotateCcw,
  Users,
  Volume2,
  XCircle,
} from "lucide-react";
import { SpeakerEditor } from "../components/SpeakerEditor";
import { TranscriptEditor } from "../components/TranscriptEditor";
import {
  cancelDubbingJob,
  extractApiError,
  fetchDubbingStatus,
  fetchExtractedAudioBlobUrl,
  fetchExtractedAudioInfo,
  fetchSpeakers,
  fetchTranscript,
  retryDubbingJob,
  startDiarization,
  startTranscription,
} from "../services/api";
import type {
  DubbingJob,
  ExtractedAudioInfo,
  SpeakerProfile,
  SpeechSegment,
  TranscriptData,
} from "../types/api";
import { formatDuration, formatShortDate } from "../utils/format";

export function ProcessingPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const numericJobId = Number(jobId);

  const [job, setJob] = useState<DubbingJob | null>(null);
  const [audioInfo, setAudioInfo] = useState<ExtractedAudioInfo | null>(null);
  const [transcript, setTranscript] = useState<TranscriptData | null>(null);
  const [speakers, setSpeakers] = useState<SpeakerProfile[]>([]);
  const [transcribing, setTranscribing] = useState(false);
  const [diarizing, setDiarizing] = useState(false);
  const [origAudioUrl, setOrigAudioUrl] = useState<string | null>(null);
  const [asrAudioUrl, setAsrAudioUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    if (!Number.isFinite(numericJobId) || numericJobId <= 0) {
      setError("Invalid dubbing job ID.");
      setLoading(false);
      return;
    }

    try {
      const currentJob = await fetchDubbingStatus(numericJobId);
      setJob(currentJob);
      setError(null);

      const [info, transcriptRes, speakersRes] = await Promise.all([
        fetchExtractedAudioInfo(numericJobId),
        fetchTranscript(numericJobId),
        fetchSpeakers(numericJobId),
      ]);
      setAudioInfo(info);
      setTranscript(transcriptRes);
      setSpeakers(speakersRes.speakers);
    } catch (err) {
      setError(extractApiError(err, "Failed to load job status."));
    } finally {
      setLoading(false);
    }
  }, [numericJobId]);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "processing")) {
      return;
    }
    const timer = window.setInterval(loadStatus, 3000);
    return () => window.clearInterval(timer);
  }, [job, loadStatus]);

  useEffect(() => {
    return () => {
      if (origAudioUrl) URL.revokeObjectURL(origAudioUrl);
      if (asrAudioUrl) URL.revokeObjectURL(asrAudioUrl);
    };
  }, [origAudioUrl, asrAudioUrl]);

  const handleLoadAudioPreview = async (variant: "original" | "asr") => {
    try {
      const url = await fetchExtractedAudioBlobUrl(numericJobId, variant);
      if (variant === "original") {
        if (origAudioUrl) URL.revokeObjectURL(origAudioUrl);
        setOrigAudioUrl(url);
      } else {
        if (asrAudioUrl) URL.revokeObjectURL(asrAudioUrl);
        setAsrAudioUrl(url);
      }
    } catch (err) {
      setError(extractApiError(err, "Could not load extracted audio stream."));
    }
  };

  const handleCancel = async () => {
    try {
      await cancelDubbingJob(numericJobId);
      await loadStatus();
    } catch (err) {
      setError(extractApiError(err, "Could not cancel dubbing job."));
    }
  };

  const handleRetry = async () => {
    try {
      await retryDubbingJob(numericJobId);
      await loadStatus();
    } catch (err) {
      setError(extractApiError(err, "Could not retry dubbing job."));
    }
  };

  const handleRunTranscription = async () => {
    setError(null);
    setTranscribing(true);
    try {
      await startTranscription(numericJobId);
      await loadStatus();
    } catch (err) {
      setError(extractApiError(err, "Could not start speech recognition."));
    } finally {
      setTranscribing(false);
    }
  };

  const handleRunDiarization = async () => {
    setError(null);
    setDiarizing(true);
    try {
      await startDiarization(numericJobId);
      await loadStatus();
    } catch (err) {
      setError(extractApiError(err, "Could not start speaker diarization."));
    } finally {
      setDiarizing(false);
    }
  };

  const handleSegmentUpdated = (updated: SpeechSegment) => {
    setTranscript((prev) =>
      prev
        ? {
            ...prev,
            segments: prev.segments.map((s) => (s.id === updated.id ? updated : s)),
          }
        : prev
    );
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 gap-3 text-slate-500">
        <Loader2 className="w-5 h-5 animate-spin text-indigo-500" />
        <span>Loading dubbing job #{jobId}...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="flex items-center justify-between gap-4">
        <Link
          to="/history"
          className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-slate-900 dark:hover:text-slate-100"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Dubbing History</span>
        </Link>

        {job && (
          <div className="flex items-center gap-2">
            {(job.status === "queued" || job.status === "processing") && (
              <button
                type="button"
                onClick={handleCancel}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <XCircle className="w-3.5 h-3.5" />
                <span>Cancel</span>
              </button>
            )}
            {(job.status === "failed" ||
              job.status === "cancelled" ||
              job.status === "queued") && (
              <button
                type="button"
                onClick={handleRetry}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                <span>Retry Extraction</span>
              </button>
            )}
          </div>
        )}
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-4 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-sm text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {job && (
        <>
          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-5">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
                  <Activity className="w-5 h-5 text-indigo-500" />
                  <span>
                    Job #{job.id}: {job.video_filename || `Video #${job.video_id}`}
                  </span>
                </h1>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                  Language Pair:{" "}
                  <span className="uppercase font-semibold">
                    {job.source_language || "auto"} → {job.target_language}
                  </span>{" "}
                  • Created {formatShortDate(job.created_at)}
                </p>
              </div>
              <span className="inline-flex self-start px-3 py-1 rounded-full text-xs font-semibold bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {job.status} ({job.progress}%)
              </span>
            </div>

            <div className="space-y-1.5">
              <div className="flex justify-between text-xs font-medium text-slate-500 dark:text-slate-400">
                <span>Current Step: {job.current_step || "pending"}</span>
                <span>{job.progress}%</span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-indigo-600 transition-all duration-300"
                  style={{ width: `${job.progress}%` }}
                />
              </div>
            </div>

            {job.error_message && (
              <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300">
                {job.error_message}
              </div>
            )}

            {job.current_step === "queued_broker_offline" && (
              <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-900 text-xs text-amber-800 dark:text-amber-300">
                Job is saved in the database, but RabbitMQ / Celery worker is currently offline.
                Start RabbitMQ and a Celery worker, then click Retry Extraction.
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <AudioLines className="w-4 h-4 text-indigo-500" />
              <span>Phase 3: Extracted Audio Tracks</span>
            </h2>

            {audioInfo?.available ? (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                    <span className="text-slate-400 block">Duration</span>
                    <span className="font-semibold text-sm">
                      {formatDuration(audioInfo.duration)}
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                    <span className="text-slate-400 block">Original WAV</span>
                    <span className="font-semibold text-sm">
                      {audioInfo.original_sample_rate} Hz / {audioInfo.original_channels}ch
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                    <span className="text-slate-400 block">ASR WAV</span>
                    <span className="font-semibold text-sm">
                      {audioInfo.asr_sample_rate} Hz / {audioInfo.asr_channels}ch
                    </span>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                    <span className="text-slate-400 block">Peak / RMS</span>
                    <span className="font-semibold text-sm">
                      {audioInfo.peak_dbfs} / {audioInfo.rms_dbfs} dBFS
                    </span>
                  </div>
                </div>

                {audioInfo.is_silent && (
                  <p className="text-xs text-amber-600 dark:text-amber-400">
                    Warning: Extracted audio track appears nearly silent.
                  </p>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium flex items-center gap-1.5">
                        <Volume2 className="w-4 h-4 text-indigo-500" />
                        Original Preserved Audio
                      </span>
                      <button
                        type="button"
                        onClick={() => handleLoadAudioPreview("original")}
                        className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        Load Player
                      </button>
                    </div>
                    {origAudioUrl && <audio src={origAudioUrl} controls className="w-full" />}
                  </div>

                  <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-medium flex items-center gap-1.5">
                        <AudioLines className="w-4 h-4 text-emerald-500" />
                        ASR 16 kHz Mono WAV
                      </span>
                      <button
                        type="button"
                        onClick={() => handleLoadAudioPreview("asr")}
                        className="text-xs font-medium text-indigo-600 dark:text-indigo-400 hover:underline"
                      >
                        Load Player
                      </button>
                    </div>
                    {asrAudioUrl && <audio src={asrAudioUrl} controls className="w-full" />}
                  </div>
                </div>
              </div>
            ) : (
              <p className="text-sm text-slate-500 dark:text-slate-400">
                Extracted audio files are not available yet.
              </p>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <FileText className="w-4 h-4 text-indigo-500" />
                <span>Phase 4: Speech Recognition & Original Transcript</span>
              </h2>

              {audioInfo?.available && job.status !== "cancelled" && (
                <button
                  type="button"
                  onClick={handleRunTranscription}
                  disabled={transcribing || job.status === "processing"}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-semibold transition"
                >
                  {transcribing ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Mic className="w-3.5 h-3.5" />
                  )}
                  <span>
                    {transcript && transcript.segments.length > 0
                      ? "Re-run Transcription"
                      : "Run Speech Recognition"}
                  </span>
                </button>
              )}
            </div>

            <TranscriptEditor
              segments={transcript?.segments || []}
              speakers={speakers}
              sourceLanguage={transcript?.source_language ?? job.source_language}
              onSegmentUpdated={handleSegmentUpdated}
            />
          </section>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <h2 className="text-base font-semibold flex items-center gap-2">
                <Users className="w-4 h-4 text-indigo-500" />
                <span>Phase 5: Speaker Diarization & Voice Authorization</span>
              </h2>

              {audioInfo?.available && job.status !== "cancelled" && (
                <button
                  type="button"
                  onClick={handleRunDiarization}
                  disabled={diarizing || job.status === "processing"}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-xs font-semibold transition"
                >
                  {diarizing ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Users className="w-3.5 h-3.5" />
                  )}
                  <span>
                    {speakers.length > 1 ? "Re-run Diarization" : "Detect Speakers"}
                  </span>
                </button>
              )}
            </div>

            <SpeakerEditor
              jobId={numericJobId}
              speakers={speakers}
              segments={transcript?.segments || []}
              onRefreshAll={loadStatus}
            />
          </section>
        </>
      )}
    </div>
  );
}
