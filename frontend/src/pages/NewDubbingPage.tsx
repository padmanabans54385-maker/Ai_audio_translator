import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Film,
  Languages,
  Loader2,
} from "lucide-react";
import { VideoUploadPanel } from "../components/VideoUploadPanel";
import { useAuth } from "../hooks/useAuth";
import {
  extractApiError,
  fetchSupportedPairs,
  fetchVideos,
  startDubbingJob,
  validateLanguagePair,
} from "../services/api";
import type {
  LanguagePairValidation,
  SupportedPairsResponse,
  VideoMetadata,
} from "../types/api";
import { formatDuration } from "../utils/format";

const PIPELINE_PHASES = [
  "1. Upload Video",
  "2. Source Language",
  "3. Target Language",
  "4. Detect Speakers",
  "5. Edit Transcript",
  "6. Review Translation",
  "7. Configure Voices",
  "8. Generate Audio",
  "9. Render Video",
  "10. Download Result",
];

export function NewDubbingPage() {
  const { refreshUser } = useAuth();
  const navigate = useNavigate();

  const [videos, setVideos] = useState<VideoMetadata[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState<number | "">("");
  const [pairs, setPairs] = useState<SupportedPairsResponse | null>(null);
  const [sourceLanguage, setSourceLanguage] = useState("auto");
  const [targetLanguage, setTargetLanguage] = useState("es");
  const [pairValidation, setPairValidation] = useState<LanguagePairValidation | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadInitialData = useCallback(async () => {
    try {
      const [videoList, pairData] = await Promise.all([
        fetchVideos(),
        fetchSupportedPairs(),
      ]);
      setVideos(videoList);
      setPairs(pairData);
      if (videoList.length > 0 && selectedVideoId === "") {
        setSelectedVideoId(videoList[0].id);
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to initialize dubbing workspace."));
    } finally {
      setLoading(false);
    }
  }, [selectedVideoId]);

  useEffect(() => {
    loadInitialData();
  }, [loadInitialData]);

  useEffect(() => {
    if (!targetLanguage) return;
    let active = true;
    validateLanguagePair(sourceLanguage, targetLanguage)
      .then((res) => {
        if (active) setPairValidation(res);
      })
      .catch(() => {
        if (active) setPairValidation(null);
      });
    return () => {
      active = false;
    };
  }, [sourceLanguage, targetLanguage]);

  const handleVideoUploaded = async (video: VideoMetadata) => {
    setVideos((prev) => [video, ...prev]);
    setSelectedVideoId(video.id);
    await refreshUser();
  };

  const handleCreateJob = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    if (selectedVideoId === "") {
      setError("Please upload or select a source video first.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await startDubbingJob({
        video_id: Number(selectedVideoId),
        source_language: sourceLanguage,
        target_language: targetLanguage,
      });
      navigate(`/dubbing/${created.id}`);
    } catch (err) {
      setError(extractApiError(err, "Could not create dubbing job."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">New Dubbing Project</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload a source video, choose source & validated international target languages,
          and queue your dubbing project.
        </p>
      </div>

      {/* 10-Step Progress Overview */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {PIPELINE_PHASES.map((label, idx) => {
            const active = idx < 3;
            return (
              <div
                key={label}
                className={`px-3 py-2 rounded-xl text-xs font-medium border ${
                  active
                    ? "bg-indigo-50 border-indigo-200 text-indigo-700 dark:bg-indigo-950/70 dark:border-indigo-900 dark:text-indigo-300"
                    : "bg-slate-50 border-slate-200 text-slate-500 dark:bg-slate-950 dark:border-slate-800 dark:text-slate-500"
                }`}
              >
                {label}
              </div>
            );
          })}
        </div>
      </div>

      {loading ? (
        <div className="flex items-center gap-2 text-slate-500 py-8">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span>Loading workspace...</span>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <section className="space-y-4">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Film className="w-4 h-4 text-indigo-500" />
              <span>Step 1: Upload New Video</span>
            </h2>
            <VideoUploadPanel onUploaded={handleVideoUploaded} />
          </section>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-5 h-fit">
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Languages className="w-4 h-4 text-indigo-500" />
              <span>Steps 2–3: Configure Video & Languages</span>
            </h2>

            {error && (
              <div
                role="alert"
                className="flex items-start gap-2 p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-sm text-rose-700 dark:text-rose-300"
              >
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleCreateJob} className="space-y-4">
              <div>
                <label htmlFor="select-video" className="block text-sm font-medium mb-1.5">
                  Select Source Video
                </label>
                <select
                  id="select-video"
                  value={selectedVideoId}
                  onChange={(e) =>
                    setSelectedVideoId(e.target.value ? Number(e.target.value) : "")
                  }
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                >
                  <option value="">-- Choose an uploaded video --</option>
                  {videos.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.original_filename || `Video #${v.id}`} ({formatDuration(v.duration)})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="source-lang" className="block text-sm font-medium mb-1.5">
                  Original Speech Language
                </label>
                <select
                  id="source-lang"
                  value={sourceLanguage}
                  onChange={(e) => setSourceLanguage(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                >
                  <option value="auto">Auto Detect (Faster-Whisper)</option>
                  {pairs?.source_languages.map((lang) => (
                    <option key={lang.code} value={lang.code}>
                      {lang.name} ({lang.code.toUpperCase()})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="target-lang" className="block text-sm font-medium mb-1.5">
                  Target Dubbing Language
                </label>
                <select
                  id="target-lang"
                  value={targetLanguage}
                  onChange={(e) => setTargetLanguage(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
                >
                  <optgroup label="Full Dubbing Pipeline Candidates">
                    {pairs?.target_languages.map((lang) => (
                      <option key={lang.code} value={lang.code}>
                        {lang.name} ({lang.code.toUpperCase()})
                      </option>
                    ))}
                  </optgroup>
                  {pairs && pairs.translation_only_languages.length > 0 && (
                    <optgroup label="Translation Only (No Chatterbox TTS)">
                      {pairs.translation_only_languages.map((lang) => (
                        <option key={lang.code} value={lang.code}>
                          {lang.name} ({lang.code.toUpperCase()}) — Unsupported TTS
                        </option>
                      ))}
                    </optgroup>
                  )}
                </select>
              </div>

              {pairValidation && (
                <div
                  className={`flex items-start gap-2 p-3 rounded-xl text-xs border ${
                    pairValidation.is_supported
                      ? "bg-emerald-50 border-emerald-200 text-emerald-700 dark:bg-emerald-950/50 dark:border-emerald-900 dark:text-emerald-300"
                      : "bg-amber-50 border-amber-200 text-amber-800 dark:bg-amber-950/50 dark:border-amber-900 dark:text-amber-300"
                  }`}
                >
                  {pairValidation.is_supported ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                  ) : (
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  )}
                  <span>
                    {pairValidation.is_supported
                      ? "Selected language pair is eligible across ASR, MADLAD-400 translation, and Chatterbox TTS."
                      : pairValidation.reason}
                  </span>
                </div>
              )}

              <button
                type="submit"
                disabled={
                  submitting ||
                  selectedVideoId === "" ||
                  (pairValidation !== null && !pairValidation.is_supported)
                }
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white text-sm font-semibold transition"
              >
                {submitting ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <ArrowRight className="w-4 h-4" />
                )}
                <span>{submitting ? "Creating Dubbing Job..." : "Queue Dubbing Job"}</span>
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
