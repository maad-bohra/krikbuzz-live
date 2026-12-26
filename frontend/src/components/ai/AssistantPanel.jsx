import { useState } from "react";
import { usePolled } from "../../hooks/usePolled.js";
import api, { errorMessage } from "../../services/api.js";

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export default function AssistantPanel() {
  const summary = usePolled("/matches/demo/summary", 15000);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);

  const ask = async (text, speak = false) => {
    if (!text.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/matches/demo/ask", { question: text });
      setAnswer(res.data.answer);
      if (speak && "speechSynthesis" in window) {
        speechSynthesis.cancel();
        speechSynthesis.speak(new SpeechSynthesisUtterance(res.data.answer));
      }
    } catch (err) {
      setAnswer("");
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const listen = () => {
    const rec = new Recognition();
    rec.lang = "en-IN";
    rec.onresult = (e) => {
      const text = e.results[0][0].transcript;
      setQuestion(text);
      ask(text, true);  // spoken question, spoken answer
    };
    rec.onerror = () => setError("Could not hear you. Check the microphone permission and try again.");
    rec.onend = () => setListening(false);
    setListening(true);
    rec.start();
  };

  return (
    <div className="pt-5">
      <form onSubmit={(e) => { e.preventDefault(); ask(question); }} className="flex gap-3">
        <input aria-label="Question" value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={300}
          placeholder="Who is the top scorer?" className="h-11 min-w-0 flex-1 rounded border border-line bg-white px-3" />
        {Recognition && (
          <button type="button" onClick={listen} disabled={listening || busy}
            className="h-11 rounded border border-line bg-white px-4 text-sm font-semibold">{listening ? "Listening" : "Speak"}</button>
        )}
        <button disabled={busy} className="h-11 rounded bg-ink px-5 font-semibold text-white disabled:opacity-60">{busy ? "Asking" : "Ask"}</button>
      </form>
      {answer && <p className="mt-4 border-l-4 border-pitch bg-white px-4 py-3">{answer}</p>}
      {error && <p role="alert" className="mt-3 text-sm text-wicket">{error}</p>}
      {summary.data?.items.length > 0 && (
        <div className="mt-8">
          <h3 className="border-b-2 border-ink pb-2 font-bold">Match summaries</h3>
          {summary.data.items.map((item, i) => (
            <div key={i} className="border-b border-line py-4">
              <p className="font-bold capitalize">{item.type}</p>
              <p className="mt-1 text-[15px] leading-relaxed">{item.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
