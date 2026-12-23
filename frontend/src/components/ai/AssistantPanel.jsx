import { useState } from "react";
import { usePolled } from "../../hooks/usePolled.js";
import api, { errorMessage } from "../../services/api.js";

export default function AssistantPanel() {
  const summary = usePolled("/matches/demo/summary", 15000);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const ask = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/matches/demo/ask", { question });
      setAnswer(res.data.answer);
    } catch (err) {
      setAnswer("");
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="mt-6 space-y-3 rounded-2xl bg-white p-3 shadow-sm">
      <h2 className="font-semibold">AI cricket assistant</h2>
      <form onSubmit={ask} className="flex gap-2">
        <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={300}
          placeholder="Who is the top scorer?" className="min-w-0 flex-1 rounded-lg border px-3 py-2" />
        <button disabled={busy} className="rounded-lg bg-blue-950 px-4 text-white disabled:opacity-50">
          {busy ? "…" : "Ask"}
        </button>
      </form>
      {answer && <p className="rounded-lg bg-blue-50 p-3 text-sm">{answer}</p>}
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
      {summary.data?.items.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold">Match summaries</h3>
          {summary.data.items.map((s, i) => (
            <p key={i} className="mt-1 text-sm text-slate-700"><b className="capitalize">{s.type}:</b> {s.text}</p>
          ))}
        </div>
      )}
    </section>
  );
}
