import { useCallback, useEffect, useState } from "react";
import { Film, Loader2, Play, Trash2 } from "lucide-react";
import { VideoUploadPanel } from "../components/VideoUploadPanel";
import { useAuth } from "../hooks/useAuth";
import {
  deleteVideo,
  extractApiError,
  fetchVideoBlobUrl,
  fetchVideos,
} from "../services/api";
import type { VideoMetadata } from "../types/api";
import { formatBytes, formatDuration, formatShortDate } from "../utils/format";

export function VideoUploadPage() {
  const { refreshUser } = useAuth();
  const [videos, setVideos] = useState<VideoMetadata[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [previewVideoId, setPreviewVideoId] = useState<number | null>(null);
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);

  const loadVideos = useCallback(async () => {
    try {
      const items = await fetchVideos();
      setVideos(items);
      setError(null);
    } catch (err) {
      setError(extractApiError(err, "Failed to load uploaded videos."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadVideos();
  }, [loadVideos]);

  useEffect(() => {
    return () => {
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
    };
  }, [previewBlobUrl]);

  const handleUploaded = async () => {
    await Promise.all([loadVideos(), refreshUser()]);
  };

  const handlePreview = async (videoId: number) => {
    if (previewVideoId === videoId) {
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
      setPreviewVideoId(null);
      setPreviewBlobUrl(null);
      return;
    }

    try {
      const url = await fetchVideoBlobUrl(videoId);
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
      setPreviewVideoId(videoId);
      setPreviewBlobUrl(url);
    } catch (err) {
      setError(extractApiError(err, "Unable to load video preview."));
    }
  };

  const handleDelete = async (videoId: number) => {
    try {
      await deleteVideo(videoId);
      if (previewVideoId === videoId) {
        if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
        setPreviewVideoId(null);
        setPreviewBlobUrl(null);
      }
      await Promise.all([loadVideos(), refreshUser()]);
    } catch (err) {
      setError(extractApiError(err, "Failed to delete video."));
    }
  };

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Video Upload</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload source videos in MP4, MOV, MKV, AVI, or WebM format.
        </p>
      </div>

      <VideoUploadPanel onUploaded={handleUploaded} />

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="text-base font-semibold">Your Uploaded Videos ({videos.length})</h2>
        </div>

        {loading ? (
          <div className="p-8 flex items-center justify-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span className="text-sm">Loading videos...</span>
          </div>
        ) : videos.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500 dark:text-slate-400">
            No uploaded videos yet.
          </div>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {videos.map((video) => (
              <div key={video.id} className="p-5 space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <Film className="w-5 h-5 text-indigo-500 shrink-0" />
                    <div className="min-w-0">
                      <p className="text-sm font-semibold truncate">
                        {video.original_filename || `Video #${video.id}`}
                      </p>
                      <p className="text-xs text-slate-500 dark:text-slate-400">
                        {formatBytes(video.file_size)} • {formatDuration(video.duration)} •{" "}
                        {formatShortDate(video.created_at)}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handlePreview(video.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <Play className="w-3.5 h-3.5" />
                      <span>{previewVideoId === video.id ? "Hide Preview" : "Preview"}</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(video.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-200 dark:border-rose-900 text-rose-600 dark:text-rose-400 text-xs font-medium hover:bg-rose-50 dark:hover:bg-rose-950/60"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      <span>Delete</span>
                    </button>
                  </div>
                </div>

                {previewVideoId === video.id && previewBlobUrl && (
                  <video
                    src={previewBlobUrl}
                    controls
                    className="w-full max-h-80 rounded-xl bg-black"
                  />
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
