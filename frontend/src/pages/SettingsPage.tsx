import { useEffect, useState } from "react";
import { Activity, Moon, ShieldCheck, Sun } from "lucide-react";
import { useTheme } from "../hooks/useTheme";
import { fetchHealthStatus } from "../services/api";
import type { HealthStatus } from "../types/health";

export function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    fetchHealthStatus()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Appearance preferences, privacy policy, and backend runtime status.
        </p>
      </div>

      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
        <h2 className="text-base font-semibold">Theme</h2>
        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => setTheme("light")}
            className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-medium ${
              theme === "light"
                ? "border-indigo-500 bg-indigo-50 text-indigo-700"
                : "border-slate-200 dark:border-slate-700"
            }`}
          >
            <Sun className="w-4 h-4" />
            <span>Light</span>
          </button>
          <button
            type="button"
            onClick={() => setTheme("dark")}
            className={`flex items-center gap-2 px-4 py-2.5 rounded-xl border text-sm font-medium ${
              theme === "dark"
                ? "border-indigo-500 bg-indigo-950 text-indigo-300"
                : "border-slate-200 dark:border-slate-700"
            }`}
          >
            <Moon className="w-4 h-4" />
            <span>Dark</span>
          </button>
        </div>
      </section>

      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-500" />
          <span>Voice Cloning Authorization & Retention</span>
        </h2>
        <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
          Voice cloning in DubStudio AI requires explicit authorization from the speaker whose
          voice is being cloned. Reference voice samples are scoped to the associated dubbing job
          and can be deleted at any time from your workspace or profile.
        </p>
      </section>

      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-2">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Activity className="w-4 h-4 text-indigo-500" />
          <span>System Diagnostics</span>
        </h2>
        {health ? (
          <dl className="grid grid-cols-2 gap-2 text-sm pt-1">
            <dt className="text-slate-500">API Status</dt>
            <dd className="font-medium uppercase">{health.status}</dd>
            <dt className="text-slate-500">Database</dt>
            <dd className="font-medium">
              {health.database_connected ? `Connected (${health.database_dialect})` : "Offline"}
            </dd>
            <dt className="text-slate-500">RabbitMQ Broker</dt>
            <dd className="font-medium">
              {health.broker_connected ? "Connected" : "Offline (local dev)"}
            </dd>
            <dt className="text-slate-500">Compute Device</dt>
            <dd className="font-medium uppercase">{health.ai_device}</dd>
          </dl>
        ) : (
          <p className="text-sm text-slate-500">Backend health information unavailable.</p>
        )}
      </section>
    </div>
  );
}
