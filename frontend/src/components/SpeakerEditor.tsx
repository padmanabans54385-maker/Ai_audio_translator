import { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  GitMerge,
  Loader2,
  Scissors,
  ShieldCheck,
  Trash2,
  Upload,
  UserCheck,
  Users,
  Volume2,
} from "lucide-react";
import {
  deleteSpeakerReferenceAudio,
  extractApiError,
  fetchSpeakerSampleBlobUrl,
  mergeSpeakers,
  splitSpeaker,
  updateSpeakerProfile,
  uploadSpeakerReferenceAudio,
} from "../services/api";
import type { SpeakerProfile, SpeechSegment } from "../types/api";

interface SpeakerEditorProps {
  jobId: number;
  speakers: SpeakerProfile[];
  segments: SpeechSegment[];
  onRefreshAll: () => Promise<void>;
}

export function SpeakerEditor({
  jobId,
  speakers,
  segments,
  onRefreshAll,
}: SpeakerEditorProps) {
  const [nameDrafts, setNameDrafts] = useState<Record<number, string>>({});
  const [consentText, setConsentText] = useState<Record<number, string>>({});
  const [consentChecked, setConsentChecked] = useState<Record<number, boolean>>({});
  const [sampleUrls, setSampleUrls] = useState<Record<number, string>>({});
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Merge state
  const [mergeSourceId, setMergeSourceId] = useState<number | "">("");
  const [mergeTargetId, setMergeTargetId] = useState<number | "">("");

  // Split state
  const [splitSpeakerId, setSplitSpeakerId] = useState<number | "">("");
  const [splitSegmentIds, setSplitSegmentIds] = useState<number[]>([]);
  const [splitNewName, setSplitNewName] = useState("");

  useEffect(() => {
    return () => {
      Object.values(sampleUrls).forEach((url) => URL.revokeObjectURL(url));
    };
  }, [sampleUrls]);

  const handleRename = async (sp: SpeakerProfile) => {
    const nextName = (nameDrafts[sp.id] ?? sp.speaker_name ?? "").trim();
    if (!nextName) return;
    setError(null);
    setBusyId(sp.id);
    try {
      await updateSpeakerProfile(sp.id, { speaker_name: nextName });
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to update speaker name."));
    } finally {
      setBusyId(null);
    }
  };

  const handleAuthorize = async (sp: SpeakerProfile) => {
    const declaration = (
      consentText[sp.id] ??
      sp.consent_declaration ??
      "I confirm explicit permission from this speaker to clone their voice."
    ).trim();
    if (!consentChecked[sp.id] && sp.consent_status !== "authorized") {
      setError("Please check the authorization confirmation box first.");
      return;
    }
    setError(null);
    setBusyId(sp.id);
    try {
      await updateSpeakerProfile(sp.id, {
        consent_status: "authorized",
        consent_declaration: declaration,
      });
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to authorize speaker voice cloning."));
    } finally {
      setBusyId(null);
    }
  };

  const handleUploadReference = async (sp: SpeakerProfile, file: File) => {
    const declaration = (
      consentText[sp.id] ??
      sp.consent_declaration ??
      "I confirm explicit permission from this speaker to use this reference voice sample."
    ).trim();
    const confirmed = Boolean(consentChecked[sp.id] || sp.consent_status === "authorized");
    if (!confirmed) {
      setError("Confirm speaker voice authorization before uploading a reference sample.");
      return;
    }
    setError(null);
    setBusyId(sp.id);
    try {
      await uploadSpeakerReferenceAudio(sp.id, file, true, declaration);
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to upload reference audio."));
    } finally {
      setBusyId(null);
    }
  };

  const handleDeleteSample = async (sp: SpeakerProfile) => {
    setError(null);
    setBusyId(sp.id);
    try {
      await deleteSpeakerReferenceAudio(sp.id);
      if (sampleUrls[sp.id]) {
        URL.revokeObjectURL(sampleUrls[sp.id]);
        setSampleUrls((prev) => {
          const copy = { ...prev };
          delete copy[sp.id];
          return copy;
        });
      }
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to delete voice sample."));
    } finally {
      setBusyId(null);
    }
  };

  const handleLoadSample = async (speakerId: number) => {
    setError(null);
    try {
      const url = await fetchSpeakerSampleBlobUrl(speakerId);
      setSampleUrls((prev) => {
        if (prev[speakerId]) URL.revokeObjectURL(prev[speakerId]);
        return { ...prev, [speakerId]: url };
      });
    } catch (err) {
      setError(extractApiError(err, "Could not load speaker sample."));
    }
  };

  const handleMerge = async () => {
    if (mergeSourceId === "" || mergeTargetId === "") return;
    setError(null);
    try {
      await mergeSpeakers(jobId, Number(mergeSourceId), Number(mergeTargetId));
      setMergeSourceId("");
      setMergeTargetId("");
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to merge speakers."));
    }
  };

  const handleSplit = async () => {
    if (splitSpeakerId === "" || splitSegmentIds.length === 0) return;
    setError(null);
    try {
      await splitSpeaker(
        jobId,
        Number(splitSpeakerId),
        splitSegmentIds,
        splitNewName.trim() || undefined
      );
      setSplitSpeakerId("");
      setSplitSegmentIds([]);
      setSplitNewName("");
      await onRefreshAll();
    } catch (err) {
      setError(extractApiError(err, "Failed to split speaker segments."));
    }
  };

  if (speakers.length === 0) {
    return (
      <p className="text-sm text-slate-500 dark:text-slate-400">
        No speakers identified yet. Run speaker diarization once audio extraction completes.
      </p>
    );
  }

  const splitCandidateSegments = segments.filter(
    (seg) => seg.speaker_id === Number(splitSpeakerId)
  );

  return (
    <div className="space-y-6">
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 p-3 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-xs text-rose-700 dark:text-rose-300"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {speakers.map((sp) => {
          const isAuthorized = sp.consent_status === "authorized";
          const displayName = nameDrafts[sp.id] ?? sp.speaker_name ?? "";
          return (
            <div
              key={sp.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-950/60 p-4 space-y-3"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Users className="w-4 h-4 text-indigo-500" />
                  <span className="font-semibold text-sm">
                    {sp.speaker_label}
                    {sp.speaker_name ? ` (${sp.speaker_name})` : ""}
                  </span>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                    isAuthorized
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
                  }`}
                >
                  {sp.segment_count} segs • {sp.consent_status}
                </span>
              </div>

              {/* Rename speaker */}
              <div className="flex gap-2">
                <input
                  type="text"
                  aria-label={`Rename ${sp.speaker_label}`}
                  placeholder="Assign name (e.g. Host)"
                  value={displayName}
                  onChange={(e) =>
                    setNameDrafts((prev) => ({ ...prev, [sp.id]: e.target.value }))
                  }
                  className="flex-1 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />
                <button
                  type="button"
                  onClick={() => handleRename(sp)}
                  disabled={busyId === sp.id}
                  className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  Rename
                </button>
              </div>

              {/* Listen / Delete Sample */}
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  {sp.has_reference_audio ? (
                    <>
                      <button
                        type="button"
                        onClick={() => handleLoadSample(sp.id)}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-indigo-50 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 text-xs font-medium"
                      >
                        <Volume2 className="w-3.5 h-3.5" />
                        <span>Listen Sample</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteSample(sp)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-rose-200 dark:border-rose-900 text-rose-600 dark:text-rose-400 text-xs"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Delete Sample</span>
                      </button>
                    </>
                  ) : (
                    <span className="text-xs text-slate-400">No voice sample stored</span>
                  )}
                </div>
                {sampleUrls[sp.id] && (
                  <audio src={sampleUrls[sp.id]} controls className="w-full h-8" />
                )}
              </div>

              {/* Voice Cloning Consent & Reference Upload */}
              <div className="pt-2 border-t border-slate-200 dark:border-slate-800 space-y-2">
                <label className="flex items-start gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(consentChecked[sp.id] || isAuthorized)}
                    onChange={(e) =>
                      setConsentChecked((prev) => ({
                        ...prev,
                        [sp.id]: e.target.checked,
                      }))
                    }
                    className="mt-0.5"
                  />
                  <span>
                    I confirm explicit authorization from this speaker to clone their voice.
                  </span>
                </label>

                <input
                  type="text"
                  placeholder="Authorization note (optional)"
                  value={consentText[sp.id] ?? sp.consent_declaration ?? ""}
                  onChange={(e) =>
                    setConsentText((prev) => ({ ...prev, [sp.id]: e.target.value }))
                  }
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                />

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleAuthorize(sp)}
                    disabled={busyId === sp.id}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-medium"
                  >
                    {busyId === sp.id ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : isAuthorized ? (
                      <CheckCircle2 className="w-3.5 h-3.5" />
                    ) : (
                      <UserCheck className="w-3.5 h-3.5" />
                    )}
                    <span>{isAuthorized ? "Authorized" : "Authorize Cloning"}</span>
                  </button>

                  <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium cursor-pointer hover:bg-slate-100 dark:hover:bg-slate-800">
                    <Upload className="w-3.5 h-3.5" />
                    <span>Upload Reference WAV</span>
                    <input
                      type="file"
                      accept=".wav,.mp3,.ogg,.flac,.m4a,.webm"
                      className="hidden"
                      onChange={(e) => {
                        const file = e.target.files?.[0];
                        if (file) handleUploadReference(sp, file);
                      }}
                    />
                  </label>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Merge & Split Tools */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
        {speakers.length > 1 && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <GitMerge className="w-3.5 h-3.5" />
              <span>Merge Duplicate Speakers</span>
            </h3>
            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Source speaker to merge"
                value={mergeSourceId}
                onChange={(e) =>
                  setMergeSourceId(e.target.value ? Number(e.target.value) : "")
                }
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">Remove speaker...</option>
                {speakers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.speaker_name || s.speaker_label}
                  </option>
                ))}
              </select>
              <select
                aria-label="Target speaker to keep"
                value={mergeTargetId}
                onChange={(e) =>
                  setMergeTargetId(e.target.value ? Number(e.target.value) : "")
                }
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">Into speaker...</option>
                {speakers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.speaker_name || s.speaker_label}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleMerge}
                disabled={
                  mergeSourceId === "" ||
                  mergeTargetId === "" ||
                  mergeSourceId === mergeTargetId
                }
                className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium disabled:opacity-40"
              >
                Merge
              </button>
            </div>
          </div>
        )}

        {segments.length > 1 && (
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4 space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
              <Scissors className="w-3.5 h-3.5" />
              <span>Separate Combined Speaker</span>
            </h3>
            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Speaker to split"
                value={splitSpeakerId}
                onChange={(e) => {
                  setSplitSpeakerId(e.target.value ? Number(e.target.value) : "");
                  setSplitSegmentIds([]);
                }}
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              >
                <option value="">Select speaker...</option>
                {speakers.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.speaker_name || s.speaker_label}
                  </option>
                ))}
              </select>
              <input
                type="text"
                placeholder="New speaker name"
                value={splitNewName}
                onChange={(e) => setSplitNewName(e.target.value)}
                className="flex-1 px-2.5 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
              />
            </div>

            {splitCandidateSegments.length > 1 && (
              <div className="max-h-28 overflow-y-auto space-y-1 border border-slate-200 dark:border-slate-800 rounded-lg p-2">
                {splitCandidateSegments.map((seg) => (
                  <label key={seg.id} className="flex items-center gap-2 text-xs">
                    <input
                      type="checkbox"
                      checked={splitSegmentIds.includes(seg.id)}
                      onChange={(e) => {
                        setSplitSegmentIds((prev) =>
                          e.target.checked
                            ? [...prev, seg.id]
                            : prev.filter((id) => id !== seg.id)
                        );
                      }}
                    />
                    <span className="truncate">
                      #{seg.segment_index + 1}: {seg.original_text}
                    </span>
                  </label>
                ))}
              </div>
            )}

            <button
              type="button"
              onClick={handleSplit}
              disabled={splitSpeakerId === "" || splitSegmentIds.length === 0}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium disabled:opacity-40"
            >
              Split Selected Segments
            </button>
          </div>
        )}
      </div>

      <p className="text-[11px] text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
        <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" />
        <span>
          Speaker diarization uses pyannote.audio Community-1 (CC-BY-4.0). Voice cloning remains
          locked until explicit speaker authorization is confirmed.
        </span>
      </p>
    </div>
  );
}
