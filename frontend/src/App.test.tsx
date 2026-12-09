import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import * as api from "./services/api";

describe("DubStudio AI Foundation App", () => {
  it("renders the foundation heading and checks backend health", async () => {
    vi.spyOn(api, "fetchHealthStatus").mockResolvedValue({
      status: "ok",
      app_name: "DubStudio AI",
      version: "0.1.0",
      environment: "test",
      database_connected: true,
      database_dialect: "sqlite",
      broker_connected: false,
      ai_device: "cpu",
    });

    render(<App />);

    expect(screen.getByText("DubStudio AI")).toBeInTheDocument();
    expect(
      screen.getByText("Open-Source Multilingual Video Dubbing Stack Ready")
    ).toBeInTheDocument();
    expect(await screen.findByText("Connected (sqlite)")).toBeInTheDocument();
  });
});
