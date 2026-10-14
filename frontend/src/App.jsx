import { useEffect, useState } from "react";
import { fetchHealth } from "./api.js";

export default function App() {
  const [state, setState] = useState({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((data) => !cancelled && setState({ status: "ok", data }))
      .catch((error) => !cancelled && setState({ status: "error", error }));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <main className="app">
      <h1>MindPulse AI</h1>
      <p className="tagline">Emotion Recognition &amp; Mental Health Monitoring</p>
      <p className="disclaimer">
        Outputs are estimates from face and voice cues, not medical diagnoses.
      </p>

      <section aria-live="polite" className="card">
        <h2>Backend status</h2>
        {state.status === "loading" && <p>Checking backend…</p>}
        {state.status === "error" && (
          <p role="alert" className="bad">
            Backend unreachable: {state.error.message}
          </p>
        )}
        {state.status === "ok" && (
          <p className="good">
            {state.data.service} v{state.data.version} is {state.data.status} (
            {state.data.environment})
          </p>
        )}
      </section>
    </main>
  );
}
