import { Link } from "react-router-dom";
import {
  ArrowRight,
  AudioLines,
  CheckCircle2,
  Film,
  Globe,
  Languages,
  Mic2,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  Users,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

const FEATURES = [
  {
    icon: AudioLines,
    title: "Timestamped Speech Recognition",
    description:
      "Automatic language detection and segment-level transcription powered by Faster-Whisper.",
  },
  {
    icon: Users,
    title: "Multi-Speaker Diarization",
    description:
      "Distinguish speakers across conversations with pyannote.audio Community-1 and editable profiles.",
  },
  {
    icon: Languages,
    title: "International Translation",
    description:
      "Conversational translation across validated international languages via Google MADLAD-400-3B-MT.",
  },
  {
    icon: Mic2,
    title: "Authorized Voice Cloning",
    description:
      "Consent-gated multi-speaker voice synthesis using Resemble AI Chatterbox Multilingual.",
  },
  {
    icon: Sparkles,
    title: "Background Audio Preservation",
    description:
      "Separate music and sound effects with Demucs and re-mix dubbed dialogue cleanly via FFmpeg.",
  },
  {
    icon: ShieldCheck,
    title: "Open-Source & Privacy-First",
    description:
      "No paid AI APIs required for core functionality. Explicit voice authorization and data deletion.",
  },
];

const WORKFLOW_STEPS = [
  "Upload Video",
  "Detect / Select Language",
  "Select Target Language",
  "Detect Speakers",
  "Edit Transcript",
  "Review Translation",
  "Authorize Voices",
  "Generate Dubbed Audio",
  "Render Video & Subtitles",
  "Download Result",
];

export function LandingPage() {
  const { user } = useAuth();
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="p-2 rounded-lg bg-indigo-600 text-white">
              <Film className="w-5 h-5" />
            </div>
            <span className="text-lg font-bold tracking-tight">DubStudio AI</span>
          </Link>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="p-2 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {user ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition"
              >
                <span>Open Dashboard</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="px-4 py-2 rounded-xl text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
                >
                  Log in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium shadow-sm transition"
                >
                  <span>Get Started</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main>
        <section className="max-w-7xl mx-auto px-4 sm:px-6 pt-16 pb-20">
          <div className="max-w-3xl mx-auto text-center space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-semibold bg-indigo-50 text-indigo-700 dark:bg-indigo-950/80 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
              <Globe className="w-3.5 h-3.5" />
              <span>Open-Source International Multilingual Video Dubbing</span>
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight leading-tight">
              Translate and dub multi-speaker videos across global languages
            </h1>

            <p className="text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto">
              DubStudio AI combines Faster-Whisper, pyannote.audio, Google MADLAD-400-3B-MT,
              Chatterbox Multilingual, and FFmpeg into one transparent, consent-first dubbing
              studio.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
              <Link
                to={user ? "/dubbing/new" : "/register"}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-semibold shadow-md transition"
              >
                <span>{user ? "Start New Dubbing" : "Create Free Account"}</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                to={user ? "/languages" : "/login"}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl border border-slate-300 dark:border-slate-700 font-semibold hover:bg-slate-100 dark:hover:bg-slate-900 transition"
              >
                <span>{user ? "Explore Language Registry" : "Sign In"}</span>
              </Link>
            </div>
          </div>
        </section>

        <section className="max-w-7xl mx-auto px-4 sm:px-6 pb-20">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ icon: Icon, title, description }) => (
              <div
                key={title}
                className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 shadow-sm"
              >
                <div className="w-10 h-10 rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h2 className="text-lg font-semibold mb-2">{title}</h2>
                <p className="text-sm text-slate-600 dark:text-slate-400 leading-relaxed">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </section>

        <section className="border-t border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50 py-16">
          <div className="max-w-7xl mx-auto px-4 sm:px-6">
            <div className="text-center mb-10">
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight">
                10-Step Transparent Dubbing Workflow
              </h2>
              <p className="text-sm text-slate-600 dark:text-slate-400 mt-2">
                Full human-in-the-loop editing at every stage—never blind black-box output.
              </p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
              {WORKFLOW_STEPS.map((step, index) => (
                <div
                  key={step}
                  className="rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900 p-4 flex items-start gap-2.5"
                >
                  <CheckCircle2 className="w-4 h-4 text-indigo-500 shrink-0 mt-0.5" />
                  <div>
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      Step {index + 1}
                    </span>
                    <p className="text-sm font-medium leading-snug">{step}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
