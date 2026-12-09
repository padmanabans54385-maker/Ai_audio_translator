import { useState } from "react";
import { Check, FileText, Loader2, Save } from "lucide-react";
import { extractApiError, updateSpeechSegment } from "../services/api";
import type { SpeakerProfile, SpeechSegment } from "../types/api";

interface TranscriptEditorProps {
  segments: SpeechSegment[];
  speakers?: SpeakerProfile[];
  sourceLanguage: string | null;
  onSegmentUpdated: (updated: SpeechSegment) => void;
}

function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = (seconds % 60).toFixed(2).padStart(5, "0");
  return `${mins}:${secs}`;
}

export function TranscriptEditor({
  segments,
  speakers = [],
  sourceLanguage,
  onSegmentUpdated,
}: TranscriptEditorProps) {
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const [savingId, setSavingId] = useState<number | null>(null);
  const [savedId, setSavedId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSpeakerChange = async (seg: SpeechSegment, newSpeakerId: number) => {
    if (newSpeakerId === seg.speaker_id) return;
    setError(null);
    setSavingId(seg.id);
    try {
      const updated = await updateSpeechSegment(seg.id, { speaker_id: newSpeakerId });
      onSegmentUpdated(updated);
    } catch (err) {
      setError(extractApiError(err, "Could not reassign speaker."));
    } finally {
      setSavingId(null);
    }
  };

  const handleSave = async (seg: SpeechSegment) => {
    const draft = (drafts[seg.id] ?? seg.original_text).trim();
    if (!draft) {
      setError("Segment text cannot be empty.");
      return;
    }

    setError(null);
    setSavingId(seg.id);
    try {
      const updated = await updateSpeechSegment(seg.id, { original_text: draft });
      onSegmentUpdated(updated);
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[seg.id];
        return next;
      });
      setSavedId(seg.id);
      window.setTimeout(() => setSavedId((curr) => (curr === seg.id ? null : curr)), 2000);
    } catch (err) {
      setError(extractApiError(err, "Could not save transcript segment."));
    } finally {
      setSavingId(null);
    }
  };

  if (segments.length === 0) {
    return (
      <p className="text-sm text-slate-500 dark:text-slate-400">
        No transcript segments yet. Run speech recognition once audio extraction finishes.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
        <span className="flex items-center gap-1.5">
          <FileText className="w-3.5 h-3.5 text-indigo-500" />
          Detected / Selected Source Language:{" "}
          <strong className="uppercase text-slate-700 dark:text-slate-200">
            {sourceLanguage || "auto"}
          </strong>
        </span>
        <span>{segments.length} timestamped segments</span>
      </div>

      {error && (
        <div
          role="alert"
          className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300"
        >
          {error}
        </div>
      )}

      <div className="space-y-3">
        {segments.map((seg) => {
          const currentValue = drafts[seg.id] ?? seg.original_text;
          const isDirty = drafts[seg.id] !== undefined && drafts[seg.id].trim() !== seg.original_text;

          return (
            <div
              key={seg.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/60 p-4 space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  <span className="font-mono font-semibold text-indigo-600 dark:text-indigo-400">
                    {formatTimestamp(seg.start_time)} – {formatTimestamp(seg.end_time)}
                  </span>
                  {speakers.length > 1 ? (
                    <select
                      aria-label={`Assign speaker for segment ${seg.segment_index + 1}`}
                      value={seg.speaker_id}
                      onChange={(e) => handleSpeakerChange(seg, Number(e.target.value))}
                      className="px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800 font-medium text-xs"
                    >
                      {speakers.map((sp) => (
                        <option key={sp.id} value={sp.id}>
                          {sp.speaker_name || sp.speaker_label}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <span className="px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-800 font-medium">
                      {seg.speaker_label}
                    </span>
                  )}
                  {seg.confidence !== null && (
                    <span className="text-slate-500 dark:text-slate-400">
                      Conf: {Math.round(seg.confidence * 100)}%
                    </span>
                  )}
                  {seg.is_edited && (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300 font-medium">
                      Edited
                    </span>
                  )}
                </div>

                <button
                  type="button"
                  onClick={() => handleSave(seg)}
                  disabled={savingId === seg.id || !isDirty}
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white font-medium transition"
                >
                  {savingId === seg.id ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : savedId === seg.id ? (
                    <Check className="w-3.5 h-3.5" />
                  ) : (
                    <Save className="w-3.5 h-3.5" />
                  )}
                  <span>{savedId === seg.id ? "Saved" : "Save"}</span>
                </button>
              </div>

              <textarea
                aria-label={`Transcript segment ${seg.segment_index + 1}`}
                rows={2}
                value={currentValue}
                onChange={(e) =>
                  setDrafts((prev) => ({ ...prev, [seg.id]: e.target.value }))
                }
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
