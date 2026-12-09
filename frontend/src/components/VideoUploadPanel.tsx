import { useEffect, useRef, useState, type DragEvent } from "react";
import { AlertCircle, CheckCircle2, Film, Loader2, UploadCloud, X } from "lucide-react";
import { extractApiError, uploadVideo } from "../services/api";
import type { VideoMetadata } from "../types/api";
import { formatBytes, formatDuration } from "../utils/format";

const ALLOWED_EXTENSIONS = [".mp4", ".mov", ".mkv", ".avi", ".webm"];
const MAX_CLIENT_BYTES = 500 * 1024 * 1024;

interface VideoUploadPanelProps {
  onUploaded?: (video: VideoMetadata) => void;
}

export function VideoUploadPanel({ onUploaded }: VideoUploadPanelProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadedVideo, setUploadedVideo] = useState<VideoMetadata | null>(null);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const validateAndSelectFile = (file: File) => {
    setError(null);
    setUploadedVideo(null);
    setProgress(0);

    const lowerName = file.name.toLowerCase();
    const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!hasAllowedExt) {
      setError(`Unsupported format. Please select ${ALLOWED_EXTENSIONS.join(", ")}.`);
      return;
    }

    if (file.size === 0) {
      setError("Selected file is empty.");
      return;
    }

    if (file.size > MAX_CLIENT_BYTES) {
      setError("File exceeds the 500 MB upload limit.");
      return;
    }

    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragActive(false);
    const file = e.dataTransfer.files?.[0];
    if (file) validateAndSelectFile(file);
  };

  const handleUpload = async () => {
    if (!selectedFile) return;
    setError(null);
    setUploading(true);
    setProgress(0);

    try {
      const created = await uploadVideo(selectedFile, setProgress);
      setUploadedVideo(created);
      onUploaded?.(created);
    } catch (err) {
      setError(extractApiError(err, "Video upload failed."));
    } finally {
      setUploading(false);
    }
  };

  const handleClear = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setSelectedFile(null);
    setPreviewUrl(null);
    setProgress(0);
    setError(null);
    setUploadedVideo(null);
    if (inputRef.current) inputRef.current.value = "";
  };

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        onClick={() => !uploading && inputRef.current?.click()}
        role="button"
        tabIndex={0}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !uploading) {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        className={`rounded-2xl border-2 border-dashed p-8 text-center cursor-pointer transition ${
          dragActive
            ? "border-indigo-500 bg-indigo-50/70 dark:bg-indigo-950/40"
            : "border-slate-300 dark:border-slate-700 hover:border-indigo-400 bg-white dark:bg-slate-900"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept={ALLOWED_EXTENSIONS.join(",")}
          className="hidden"
          aria-label="Choose video file"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) validateAndSelectFile(file);
          }}
        />
        <UploadCloud className="w-10 h-10 text-indigo-500 mx-auto mb-3" />
        <p className="text-sm font-semibold">
          Drag and drop your video here, or click to browse
        </p>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Supports MP4, MOV, MKV, AVI, WebM (up to 500 MB)
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2.5 p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-sm text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {selectedFile && (
        <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="p-2.5 rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400">
                <Film className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-semibold truncate">{selectedFile.name}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {formatBytes(selectedFile.size)}
                  {uploadedVideo?.duration ? ` • ${formatDuration(uploadedVideo.duration)}` : ""}
                </p>
              </div>
            </div>
            {!uploading && (
              <button
                type="button"
                onClick={handleClear}
                aria-label="Clear selected video"
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {previewUrl && (
            <video
              src={previewUrl}
              controls
              className="w-full max-h-72 rounded-xl bg-black"
            />
          )}

          {uploading && (
            <div className="space-y-1.5">
              <div className="flex justify-between text-xs font-medium">
                <span>Uploading & inspecting media container...</span>
                <span>{progress}%</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-indigo-600 transition-all duration-150"
                  style={{ width: `${progress}%` }}
                />
              </div>
            </div>
          )}

          {uploadedVideo ? (
            <div className="flex items-center gap-2 text-sm font-medium text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 className="w-4 h-4" />
              <span>
                Uploaded and validated ({formatDuration(uploadedVideo.duration)}).
              </span>
            </div>
          ) : (
            <button
              type="button"
              onClick={handleUpload}
              disabled={uploading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-white text-sm font-semibold transition"
            >
              {uploading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <UploadCloud className="w-4 h-4" />
              )}
              <span>{uploading ? "Uploading..." : "Upload Video"}</span>
            </button>
          )}
        </div>
      )}
    </div>
  );
}
