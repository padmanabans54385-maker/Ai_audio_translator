import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  CheckCircle2,
  Clock,
  Film,
  HardDrive,
  Loader2,
  PlusCircle,
  UploadCloud,
} from "lucide-react";
import { extractApiError, fetchDashboardSummary } from "../services/api";
import type { DashboardSummary } from "../types/api";
import { formatBytes, formatShortDate } from "../utils/format";

export function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchDashboardSummary()
      .then((data) => {
        if (active) {
          setSummary(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(extractApiError(err, "Could not load dashboard metrics."));
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20 gap-3 text-slate-500">
        <Loader2 className="w-5 h-5 animate-spin text-indigo-500" />
        <span>Loading dashboard...</span>
      </div>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Overview of your uploaded videos, active dubbing jobs, and storage quota.
          </p>
        </div>

        <Link
          to="/dubbing/new"
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold shadow-sm transition"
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

      {summary && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-sm mb-2">
                <span>Total Videos</span>
                <Film className="w-4 h-4 text-indigo-500" />
              </div>
              <p className="text-3xl font-bold">{summary.total_videos_processed}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-sm mb-2">
                <span>Completed Jobs</span>
                <CheckCircle2 className="w-4 h-4 text-emerald-500" />
              </div>
              <p className="text-3xl font-bold">{summary.completed_dubbing_jobs}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-sm mb-2">
                <span>Processing / Queued</span>
                <Clock className="w-4 h-4 text-amber-500" />
              </div>
              <p className="text-3xl font-bold">{summary.processing_jobs}</p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-sm mb-2">
                <span>Available Storage</span>
                <HardDrive className="w-4 h-4 text-sky-500" />
              </div>
              <p className="text-3xl font-bold">
                {formatBytes(summary.available_storage_bytes)}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {formatBytes(summary.storage_used_bytes)} used of{" "}
                {formatBytes(summary.storage_quota_bytes)}
              </p>
            </div>
          </div>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <h2 className="text-base font-semibold">Recent Dubbing Projects</h2>
              <Link
                to="/history"
                className="text-sm text-indigo-600 dark:text-indigo-400 font-medium hover:underline"
              >
                View all
              </Link>
            </div>

            {summary.recent_jobs.length === 0 ? (
              <div className="p-10 text-center space-y-3">
                <UploadCloud className="w-10 h-10 text-slate-400 mx-auto" />
                <p className="text-sm font-medium text-slate-700 dark:text-slate-200">
                  No dubbing projects yet
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
                  Upload a video and select a validated international target language to create
                  your first dubbing project.
                </p>
                <Link
                  to="/dubbing/new"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition"
                >
                  <PlusCircle className="w-4 h-4" />
                  <span>Create Project</span>
                </Link>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
                    <tr>
                      <th className="px-6 py-3">Video</th>
                      <th className="px-6 py-3">Languages</th>
                      <th className="px-6 py-3">Status</th>
                      <th className="px-6 py-3">Progress</th>
                      <th className="px-6 py-3">Created</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {summary.recent_jobs.map((job) => (
                      <tr key={job.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="px-6 py-4 font-medium">
                          <Link
                            to={`/dubbing/${job.id}`}
                            className="text-indigo-600 dark:text-indigo-400 hover:underline"
                          >
                            {job.video_filename || `Video #${job.video_id}`}
                          </Link>
                        </td>
                        <td className="px-6 py-4 uppercase text-xs font-semibold text-slate-600 dark:text-slate-300">
                          {job.source_language || "auto"} → {job.target_language}
                        </td>
                        <td className="px-6 py-4">
                          <span className="inline-flex px-2.5 py-1 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                            {job.status}
                          </span>
                        </td>
                        <td className="px-6 py-4">{job.progress}%</td>
                        <td className="px-6 py-4 text-slate-500 dark:text-slate-400">
                          {formatShortDate(job.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
