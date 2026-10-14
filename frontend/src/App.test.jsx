import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App.jsx";

afterEach(() => vi.restoreAllMocks());

describe("App", () => {
  it("shows backend status when health check succeeds", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        status: "ok",
        service: "MindPulse AI",
        version: "0.1.0",
        environment: "test",
      }),
    });
    render(<App />);
    expect(await screen.findByText(/MindPulse AI v0.1.0 is ok/)).toBeInTheDocument();
  });

  it("shows an error when backend is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("network down"));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("network down");
  });
});
