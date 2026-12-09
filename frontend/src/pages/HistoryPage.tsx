import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History, Loader2, PlusCircle, RotateCcw, XCircle } from "lucide-react";
import {
  cancelDubbingJob,
  extractApiError,
  listDubbingJobs,
  retryDubbingJob,
} from "../services/api";
import type { DubbingJob } from "../types/api";
import { formatShortDate } from "../utils/format";

export function HistoryPage() {
  const [jobs, setJobs] = useState<DubbingJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadJobs = useCallback(async () => {
    try {
      const items = await listDubbingJobs();
      setJobs(items);
      setError(null);
    } catch (err) {
      setError(extractApiError(err, "Failed to load dubbing history."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const handleCancel = async (jobId: number) => {
    try {
      await cancelDubbingJob(jobId);
      await loadJobs();
    } catch (err) {
      setError(extractApiError(err, "Failed to cancel job."));
    }
  };

  const handleRetry = async (jobId: number) => {
    try {
      await retryDubbingJob(jobId);
      await loadJobs();
    } catch (err) {
      setError(extractApiError(err, "Failed to retry job."));
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dubbing History</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Track queued, active, cancelled, and completed dubbing jobs.
          </p>
        </div>
        <Link
          to="/dubbing/new"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold transition"
        >
          <PlusCircle className="w-4 h-4" />
          <span>New Dubbing</span>
        </Link>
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
            <span>Loading job history...</span>
          </div>
        ) : jobs.length === 0 ? (
          <div className="p-10 text-center space-y-2">
            <History className="w-8 h-8 text-slate-400 mx-auto" />
            <p className="text-sm font-medium">No dubbing jobs created yet.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
                <tr>
                  <th className="px-6 py-3">Job ID</th>
                  <th className="px-6 py-3">Video</th>
                  <th className="px-6 py-3">Pair</th>
                  <th className="px-6 py-3">Status</th>
                  <th className="px-6 py-3">Step</th>
                  <th className="px-6 py-3">Created</th>
                  <th className="px-6 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="px-6 py-4 font-mono text-xs">
                      <Link
                        to={`/dubbing/${job.id}`}
                        className="text-indigo-600 dark:text-indigo-400 hover:underline font-semibold"
                      >
                        #{job.id}
                      </Link>
                    </td>
                    <td className="px-6 py-4 font-medium">
                      {job.video_filename || `Video #${job.video_id}`}
                    </td>
                    <td className="px-6 py-4 uppercase text-xs font-semibold">
                      {job.source_language || "auto"} → {job.target_language}
                    </td>
                    <td className="px-6 py-4">
                      <span className="inline-flex px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                        {job.status} ({job.progress}%)
                      </span>
                    </td>
                    <td className="px-6 py-4 text-xs text-slate-500 dark:text-slate-400">
                      {job.current_step || "—"}
                    </td>
                    <td className="px-6 py-4 text-slate-500 dark:text-slate-400">
                      {formatShortDate(job.created_at)}
                    </td>
                    <td className="px-6 py-4 text-right space-x-2">
                      {(job.status === "queued" || job.status === "processing") && (
                        <button
                          type="button"
                          onClick={() => handleCancel(job.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-xs hover:bg-slate-100 dark:hover:bg-slate-800"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>Cancel</span>
                        </button>
                      )}
                      {(job.status === "cancelled" || job.status === "failed") && (
                        <button
                          type="button"
                          onClick={() => handleRetry(job.id)}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-indigo-200 dark:border-indigo-900 text-indigo-600 dark:text-indigo-400 text-xs hover:bg-indigo-50 dark:hover:bg-indigo-950/60"
                        >
                          <RotateCcw className="w-3.5 h-3.5" />
                          <span>Retry</span>
                        </button>
                      )}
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
