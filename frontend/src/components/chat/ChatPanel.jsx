import { useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "../../hooks/useAuth.js";
import api, { errorMessage } from "../../services/api.js";

const time = (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export default function ChatPanel({ live, removed }) {
  const { user } = useAuth();
  const [history, setHistory] = useState([]);
  const [older, setOlder] = useState(null);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const box = useRef(null);
  const stick = useRef(true);

  const load = (before) =>
    api.get("/matches/demo/chat", { params: { limit: 30, before } }).then((res) => {
      const items = [...res.data.items].reverse();
      setHistory((h) => (before ? [...items, ...h] : items));
      setOlder(res.data.next_before);
    });
  useEffect(() => { load().catch(() => {}); }, []);

  const messages = useMemo(() => {
    const seen = new Set();
    return [...history, ...live].filter((m) => !removed.includes(m.id) && !seen.has(m.id) && seen.add(m.id));
  }, [history, live, removed]);

  useEffect(() => {  // follow new messages, unless the reader scrolled up
    const el = box.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [messages.length]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setError("");
    try {
      await api.post("/matches/demo/chat", { message: text });
      setText("");
      stick.current = true;
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <section className="mt-6 rounded-2xl bg-white p-3 shadow-sm">
      <h2 className="mb-2 font-semibold">Fan chat</h2>
      <div ref={box} className="h-64 space-y-1 overflow-y-auto text-sm"
        onScroll={(e) => { const el = e.target; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60; }}>
        {older && <button onClick={() => { stick.current = false; load(older); }} className="text-xs text-blue-800">Load older messages</button>}
        {messages.length === 0 && <p className="text-slate-500">No messages yet. Say hello!</p>}
        {messages.map((m) => (
          <p key={m.id} className="group">
            <span className="text-xs text-slate-400">{time(m.created_at)} </span>
            <b>{m.user}</b>: {m.message}
            {user.role === "admin" && (
              <button aria-label="Remove message" className="ml-2 text-red-600 opacity-60"
                onClick={() => api.delete(`/admin/chat/${m.id}`).catch((err) => setError(errorMessage(err)))}>✕</button>
            )}
          </p>
        ))}
      </div>
      <form onSubmit={send} className="mt-2 flex gap-2">
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={500}
          placeholder="Type a message" className="min-w-0 flex-1 rounded-lg border px-3 py-2" />
        <button className="rounded-lg bg-blue-950 px-4 text-white">Send</button>
      </form>
      {error && <p role="alert" className="mt-1 text-sm text-red-600">{error}</p>}
    </section>
  );
}
