import { useReducer } from "react";
import AssistantPanel from "../components/ai/AssistantPanel.jsx";
import ChatPanel from "../components/chat/ChatPanel.jsx";
import { useAuth } from "../hooks/useAuth.js";
import { useWebSocket } from "../hooks/useWebSocket.js";

const empty = { chat: [], removed: [], runs: 0, wickets: 0, overs: "0.0", innings: 1, team: "", target: null,
  striker: "", bowler: "", result: null, lines: [] };

function reducer(s, { type, data, sequence }) {
  const line = (text, tone = "") => [{ id: sequence, text, tone }, ...s.lines].slice(0, 40);
  switch (type) {
    case "match_snapshot": {
      if (!data.score) return s;
      const [runs, wickets] = data.score.split("/").map(Number);
      return { ...s, runs, wickets, overs: data.overs, innings: data.innings, team: data.batting_team,
        target: data.target, striker: data.striker.name, bowler: data.bowler, result: data.result,
        lines: data.last_six.map((text, i) => ({ id: `s${i}`, text })) };
    }
    case "ball_update": {
      const tone = data.wicket ? "wicket" : data.runs >= 4 ? "boundary" : "";
      return { ...s, runs: data.total_runs, wickets: data.total_wickets, overs: data.overs,
        striker: data.batter, bowler: data.bowler, lines: line(`${data.over}.${data.ball} ${data.commentary}`, tone) };
    }
    case "match_started":
      return { ...s, innings: data.innings, team: data.batting_team, target: data.target ?? null,
        runs: 0, wickets: 0, overs: "0.0", result: null, lines: line(`Innings ${data.innings}: ${data.batting_team} to bat`) };
    case "innings_completed":
      return { ...s, lines: line(`Innings over: ${data.runs}/${data.wickets} in ${data.overs} overs`) };
    case "match_completed":
      return { ...s, result: data.result, lines: line(data.result) };
    case "ai_commentary":
      return { ...s, lines: line(`🎙 ${data.text}`, "ai") };
    case "chat_message":
      return { ...s, chat: [...s.chat, data].slice(-200) };
    case "chat_message_deleted":
      return { ...s, removed: [...s.removed, data.id] };
    default:
      return s;
  }
}

const tones = { ai: "border-blue-500 bg-blue-50", wicket: "border-red-500 bg-red-50", boundary: "border-orange-500 bg-orange-50", "": "border-slate-200" };
const dot = { connected: "bg-green-500", reconnecting: "bg-yellow-500", disconnected: "bg-red-500" };

export default function LiveMatch() {
  const { user, logout } = useAuth();
  const [s, dispatch] = useReducer(reducer, empty);
  const status = useWebSocket("demo", dispatch);

  const [o, b] = s.overs.split(".").map(Number);
  const balls = o * 6 + b;
  const crr = balls ? ((s.runs * 6) / balls).toFixed(2) : "0.00";
  const need = s.target ? Math.max(s.target - s.runs, 0) : null;

  return (
    <div className="mx-auto max-w-2xl p-4">
      <header className="mb-4 flex items-center justify-between">
        <h1 className="text-xl font-bold text-blue-950">Krikbuzz Live</h1>
        <div className="flex items-center gap-3 text-sm">
          <span className="flex items-center gap-1 capitalize">
            <span className={`h-2.5 w-2.5 rounded-full ${dot[status]}`} /> {status}
          </span>
          <span className="text-slate-500">{user.username}</span>
          <button onClick={logout} className="rounded border px-2 py-1">Log out</button>
        </div>
      </header>

      {!s.team ? (
        <div className="h-36 animate-pulse rounded-2xl bg-slate-200" />
      ) : (
        <section className="rounded-2xl bg-blue-950 p-5 text-white shadow">
          <p className="text-xs font-semibold tracking-wide text-green-400">● LIVE · INNINGS {s.innings}</p>
          <p className="mt-1 text-4xl font-extrabold">{s.team} {s.runs}/{s.wickets}</p>
          <p className="text-blue-200">{s.overs} overs · CRR {crr}</p>
          {need !== null && <p className="mt-1">Target {s.target} · need {need} runs</p>}
          <p className="mt-2 text-sm text-blue-200">{s.striker} facing {s.bowler}</p>
          {s.result && <p className="mt-2 font-semibold text-orange-300">{s.result}</p>}
        </section>
      )}

      <h2 className="mb-2 mt-6 font-semibold">Commentary</h2>
      {s.lines.length === 0 && <p className="text-slate-500">Waiting for the next ball…</p>}
      <ul className="space-y-2">
        {s.lines.map((l) => (
          <li key={l.id} className={`rounded-lg border-l-4 bg-white p-3 text-sm ${tones[l.tone ?? ""]}`}>{l.text}</li>
        ))}
      </ul>
      <ChatPanel live={s.chat} removed={s.removed} />
      <AssistantPanel />
    </div>
  );
}
