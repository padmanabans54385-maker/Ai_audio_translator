import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Activity, Database, Film, Globe, Moon, Server, Sun } from "lucide-react";
import { fetchHealthStatus } from "./services/api";
import type { HealthStatus } from "./types/health";

function FoundationHome() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [isDark, setIsDark] = useState<boolean>(true);

  useEffect(() => {
    const root = document.documentElement;
    if (isDark) {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [isDark]);

  useEffect(() => {
    let active = true;
    fetchHealthStatus()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch(() => {
        if (active) {
          setHealthError("Backend API is not reachable at the configured URL.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-indigo-600 text-white">
              <Film className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight">DubStudio AI</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                International Multilingual AI Video Dubbing Platform
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setIsDark((prev) => !prev)}
            aria-label="Toggle color theme"
            className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-sm font-medium hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            <span>{isDark ? "Light" : "Dark"}</span>
          </button>
        </div>
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-6 py-12 space-y-8">
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 shadow-sm">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-medium bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 mb-4">
            <Globe className="w-3.5 h-3.5" />
            <span>Phase 1: Project Foundation</span>
          </div>
          <h2 className="text-3xl font-bold tracking-tight mb-3">
            Open-Source Multilingual Video Dubbing Stack Ready
          </h2>
          <p className="text-slate-600 dark:text-slate-300 max-w-2xl">
            Core frontend, FastAPI backend, SQLAlchemy database schema, and Celery + RabbitMQ
            task infrastructure are initialized. Subsequent phases will enable video upload,
            Whisper ASR, pyannote diarization, MADLAD-400 translation, and Chatterbox TTS.
          </p>
        </section>

        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-slate-500 dark:text-slate-400 mb-2">
              <Activity className="w-4 h-4 text-indigo-500" />
              <span>API Status</span>
            </div>
            <p className="text-lg font-semibold">
              {health ? `${health.status.toUpperCase()} (${health.version})` : healthError ? "Offline" : "Checking..."}
            </p>
            {healthError && (
              <p className="text-xs text-amber-600 dark:text-amber-400 mt-1">{healthError}</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-slate-500 dark:text-slate-400 mb-2">
              <Database className="w-4 h-4 text-emerald-500" />
              <span>Database</span>
            </div>
            <p className="text-lg font-semibold">
              {health
                ? health.database_connected
                  ? `Connected (${health.database_dialect})`
                  : "Disconnected"
                : "Pending"}
            </p>
          </div>

          <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
            <div className="flex items-center gap-2 text-sm font-medium text-slate-500 dark:text-slate-400 mb-2">
              <Server className="w-4 h-4 text-sky-500" />
              <span>Task Broker & Compute</span>
            </div>
            <p className="text-lg font-semibold">
              {health
                ? `${health.broker_connected ? "RabbitMQ Ready" : "Broker Offline"} / ${health.ai_device.toUpperCase()}`
                : "Pending"}
            </p>
          </div>
        </section>
      </main>
    </div>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="*" element={<FoundationHome />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
