import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { VideoUploadPanel } from "./components/VideoUploadPanel";
import { AuthProvider } from "./hooks/useAuth";
import { ThemeProvider } from "./hooks/useTheme";
import { LandingPage } from "./pages/LandingPage";
import { LanguageSelectionPage } from "./pages/LanguageSelectionPage";
import { ProcessingPage } from "./pages/ProcessingPage";
import * as api from "./services/api";

function renderWithProviders(ui: React.ReactElement) {
  return render(
    <ThemeProvider>
      <AuthProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

describe("DubStudio AI Phase 2 Frontend", () => {
  it("renders the Landing Page with open-source workflow overview", () => {
    renderWithProviders(<LandingPage />);

    expect(screen.getByText("DubStudio AI")).toBeInTheDocument();
    expect(
      screen.getByText("Translate and dub multi-speaker videos across global languages")
    ).toBeInTheDocument();
    expect(screen.getByText("10-Step Transparent Dubbing Workflow")).toBeInTheDocument();
  });

  it("displays language registry capabilities and translation-only warnings", async () => {
    vi.spyOn(api, "fetchLanguages").mockResolvedValue([
      {
        code: "es",
        name: "Spanish",
        translation_available: true,
        speech_recognition_available: true,
        voice_generation_available: true,
        voice_cloning_available: true,
        validation_status: "candidate",
        notes: "Supported across full pipeline.",
      },
      {
        code: "th",
        name: "Thai",
        translation_available: true,
        speech_recognition_available: true,
        voice_generation_available: false,
        voice_cloning_available: false,
        validation_status: "translation_only",
        notes: "Not in Chatterbox Multilingual TTS list.",
      },
    ]);

    renderWithProviders(<LanguageSelectionPage />);

    expect(await screen.findByText("Spanish")).toBeInTheDocument();
    expect(screen.getByText("Thai")).toBeInTheDocument();
    expect(screen.getByText("translation_only")).toBeInTheDocument();
  });

  it("rejects unsupported video file extensions in VideoUploadPanel", () => {
    renderWithProviders(<VideoUploadPanel />);

    const input = screen.getByLabelText("Choose video file") as HTMLInputElement;
    const invalidFile = new File(["hello"], "notes.txt", { type: "text/plain" });
    fireEvent.change(input, { target: { files: [invalidFile] } });

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Unsupported format. Please select .mp4, .mov, .mkv, .avi, .webm."
    );
  });

  it("renders ProcessingPage with extracted audio diagnostics", async () => {
    vi.spyOn(api, "fetchDubbingStatus").mockResolvedValue({
      id: 42,
      video_id: 7,
      user_id: 1,
      source_language: "auto",
      target_language: "es",
      status: "audio_ready",
      progress: 25,
      current_step: "audio_extracted",
      error_message: null,
      created_at: "2026-12-09T12:00:00Z",
      completed_at: null,
      video_filename: "interview.mp4",
    });
    vi.spyOn(api, "fetchExtractedAudioInfo").mockResolvedValue({
      job_id: 42,
      available: true,
      duration: 12.5,
      original_sample_rate: 44100,
      original_channels: 2,
      asr_sample_rate: 16000,
      asr_channels: 1,
      peak_dbfs: -3.2,
      rms_dbfs: -14.5,
      is_silent: false,
    });

    render(
      <ThemeProvider>
        <AuthProvider>
          <MemoryRouter initialEntries={["/dubbing/42"]}>
            <Routes>
              <Route path="/dubbing/:jobId" element={<ProcessingPage />} />
            </Routes>
          </MemoryRouter>
        </AuthProvider>
      </ThemeProvider>
    );

    expect(await screen.findByText(/Job #42: interview\.mp4/)).toBeInTheDocument();
    expect(screen.getByText("16000 Hz / 1ch")).toBeInTheDocument();
    expect(screen.getByText("44100 Hz / 2ch")).toBeInTheDocument();
  });
});
