import { useEffect, useState } from "react";
import { Check, Globe, Loader2, Search, X } from "lucide-react";
import { extractApiError, fetchLanguages } from "../services/api";
import type { LanguageEntry } from "../types/api";

function CapabilityBadge({ enabled }: { enabled: boolean }) {
  return enabled ? (
    <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400 text-xs font-medium">
      <Check className="w-3.5 h-3.5" />
      Yes
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 text-slate-400 text-xs">
      <X className="w-3.5 h-3.5" />
      No
    </span>
  );
}

export function LanguageSelectionPage() {
  const [languages, setLanguages] = useState<LanguageEntry[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchLanguages()
      .then((items) => {
        if (active) setLanguages(items);
      })
      .catch((err) => {
        if (active) setError(extractApiError(err, "Failed to load language registry."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const filtered = languages.filter(
    (lang) =>
      lang.name.toLowerCase().includes(query.trim().toLowerCase()) ||
      lang.code.toLowerCase().includes(query.trim().toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">International Language Registry</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Verified model availability across Faster-Whisper (ASR), Google MADLAD-400-3B-MT
            (Translation), and Chatterbox Multilingual (Voice Cloning).
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter languages..."
            className="w-full pl-9 pr-3.5 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        {loading ? (
          <div className="p-10 flex items-center justify-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Loading language capabilities...</span>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-6 py-3">Language</th>
                  <th className="px-6 py-3">Code</th>
                  <th className="px-6 py-3">ASR</th>
                  <th className="px-6 py-3">Translation</th>
                  <th className="px-6 py-3">Voice Gen</th>
                  <th className="px-6 py-3">Cloning</th>
                  <th className="px-6 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filtered.map((lang) => (
                  <tr key={lang.code} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-6 py-4 font-medium flex items-center gap-2">
                      <Globe className="w-4 h-4 text-indigo-500 shrink-0" />
                      <div>
                        <span>{lang.name}</span>
                        {lang.notes && (
                          <p className="text-xs font-normal text-slate-500 dark:text-slate-400">
                            {lang.notes}
                          </p>
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-4 font-mono text-xs uppercase">{lang.code}</td>
                    <td className="px-6 py-4">
                      <CapabilityBadge enabled={lang.speech_recognition_available} />
                    </td>
                    <td className="px-6 py-4">
                      <CapabilityBadge enabled={lang.translation_available} />
                    </td>
                    <td className="px-6 py-4">
                      <CapabilityBadge enabled={lang.voice_generation_available} />
                    </td>
                    <td className="px-6 py-4">
                      <CapabilityBadge enabled={lang.voice_cloning_available} />
                    </td>
                    <td className="px-6 py-4">
                      <span
                        className={`inline-flex px-2.5 py-1 rounded-full text-xs font-medium ${
                          lang.voice_generation_available
                            ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                            : "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
                        }`}
                      >
                        {lang.validation_status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
