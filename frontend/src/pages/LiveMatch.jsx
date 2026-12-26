import { useEffect, useReducer, useState } from "react";
import AssistantPanel from "../components/ai/AssistantPanel.jsx";
import ChatPanel from "../components/chat/ChatPanel.jsx";
import BallChip from "../components/common/BallChip.jsx";
import { useWebSocket } from "../hooks/useWebSocket.js";
import api from "../services/api.js";

const empty = { chat: [], removed: [], ai: {}, fresh: null, team: "", runs: 0, wickets: 0, overs: "0.0", innings: 1, target: null,
  striker: null, nonStriker: null, bowler: "", result: null, items: [] };

// Items are keyed by their event sequence number, so history and live updates never duplicate.
const merge = (a, b) =>
  [...new Map([...a, ...b].map((i) => [i.id, i])).values()].sort((x, y) => y.id - x.id).slice(0, 150);

function reducer(s, { type, data, sequence }) {
  const add = (item) => merge(s.items, [{ id: sequence, ...item }]);
  switch (type) {
    case "history":
      return { ...s, items: merge(s.items, data),
        ai: { ...Object.fromEntries(data.filter((d) => d.ai).map((d) => [d.id, d.ai])), ...s.ai } };
    case "match_snapshot": {
      if (!data.score) return s;
      const [runs, wickets] = data.score.split("/").map(Number);
      return { ...s, runs, wickets, overs: data.overs, innings: data.innings, team: data.batting_team,
        target: data.target, striker: data.striker, nonStriker: data.non_striker, bowler: data.bowler, result: data.result };
    }
    case "ball_update":
      return { ...s, runs: data.total_runs, wickets: data.total_wickets, overs: data.overs, bowler: data.bowler,
        striker: data.striker ?? s.striker, nonStriker: data.non_striker ?? s.nonStriker,
        items: add({ over: data.over, ball: data.ball, runs: data.runs, wicket: data.wicket, extra: data.extra, text: data.commentary }) };
    case "match_started":
      return { ...s, innings: data.innings, team: data.batting_team, target: data.target ?? null, runs: 0, wickets: 0,
        overs: "0.0", result: null, striker: null, nonStriker: null, ai: {},
        items: merge([], [{ id: sequence, note: `Innings ${data.innings}: ${data.batting_team} to bat` }]) };
    case "ai_commentary":
      return { ...s, ai: { ...s.ai, [data.for_sequence]: data.text }, fresh: data.for_sequence };  // belongs to the ball it describes
    case "innings_completed":
      return { ...s, items: add({ note: `Innings over: ${data.runs}/${data.wickets} in ${data.overs} overs` }) };
    case "match_completed":
      return { ...s, result: data.result, items: add({ note: data.result }) };
    case "chat_message":
      return { ...s, chat: [...s.chat, data].slice(-200) };
    case "chat_message_deleted":
      return { ...s, removed: [...s.removed, data.id] };
    default:
      return s;
  }
}

// An AI comment takes the colour of the ball chip it belongs to: [edge, tint].
const look = (b) => b.wicket ? ["border-wicket", "bg-wicket/10"] : !b.extra && b.runs === 4 ? ["border-boundary", "bg-boundary/10"]
  : !b.extra && b.runs === 6 ? ["border-six", "bg-six/10"] : ["border-pitch", "bg-pitch/10"];

const TABS = [["chat", "Fan chat"], ["ask", "Ask the match"]];

export default function LiveMatch() {
  const [s, dispatch] = useReducer(reducer, empty);
  const [tab, setTab] = useState("chat");
  useWebSocket("demo", dispatch);

  useEffect(() => {  // the last few balls, so the page is not empty on arrival
    api.get("/matches/demo/deliveries", { params: { limit: 60 } })
      .then((res) => dispatch({ type: "history", data: res.data.items.map((d) => ({
        id: d.sequence, over: d.over, ball: d.ball, runs: d.runs, wicket: d.wicket, extra: d.extra, text: d.commentary, ai: d.ai })) }))
      .catch(() => {});
  }, []);

  const [whole, part] = s.overs.split(".").map(Number);
  const legal = whole * 6 + part;
  const crr = legal ? ((s.runs * 6) / legal).toFixed(2) : "0.00";
  const need = s.target ? s.target - s.runs : null;
  const left = 120 - legal;
  const balls = s.items.filter((i) => !i.note);
  const thisOver = balls.filter((b) => b.over === balls[0]?.over).reverse();

  return (
    <main>
      <section className="bg-pitch text-white">
        {!s.team ? <div className="mx-auto h-72 max-w-5xl animate-pulse px-5" /> : (
          <div className="mx-auto grid max-w-5xl gap-8 px-5 pb-10 pt-8 lg:grid-cols-[1fr_22rem]">
            <div>
              <p className="flex justify-between text-sm text-white/80 lg:justify-start">
                <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full bg-gold" />{s.result ? "Full time" : "Live"}</span>
                <span className="lg:hidden">Innings {s.innings}</span>
              </p>
              <h1 className="mt-5 text-3xl font-bold">{s.team}</h1>
              <div className="flex items-end gap-5">
                <p className="display text-[6.5rem] leading-[0.85] md:text-[9.5rem]"><span className="text-gold">{s.runs}</span>/{s.wickets}</p>
                <p className="pb-2 leading-tight"><b className="display text-3xl">{s.overs}</b> overs<br /><span className="text-white/70">Run rate {crr}</span></p>
              </div>
              <p className="mt-5 text-lg">
                {s.result ? s.result : need === null ? "Setting a target." : need <= 0 ? `Target of ${s.target} reached.` : (
                  <>Need <b>{need}</b> more to reach {s.target}{left > 0 && <span className="text-white/70">, at {((need * 6) / left).toFixed(2)} an over</span>}</>
                )}
              </p>
            </div>
            <div className="lg:pt-1">
              <p className="mb-3 hidden text-right text-sm text-white/80 lg:block">Innings {s.innings}</p>
              <table className="w-full text-sm">
                <thead className="text-white/70"><tr>
                  <th className="py-1 text-left font-normal">Batter</th><th className="text-right font-normal">Runs</th><th className="w-14 text-right font-normal">Balls</th>
                </tr></thead>
                <tbody>
                  {[s.striker, s.nonStriker].filter(Boolean).map((b, i) => (
                    <tr key={b.name} className="border-t border-white/25">
                      <td className="py-2 font-semibold">{b.name}{i === 0 && <span className="ml-1 text-gold" title="On strike">*</span>}</td>
                      <td className="display text-right text-2xl">{b.runs}</td><td className="text-right text-white/70">{b.balls}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-4 text-white/70">Bowling <b className="text-white">{s.bowler}</b></p>
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <span className="mr-2 text-white/70">This over</span>
                {thisOver.map((b) => <BallChip key={b.id} ball={b} onDark size="sm" />)}
              </div>
            </div>
          </div>
        )}
      </section>

      <div className="mx-auto grid max-w-5xl gap-12 px-5 py-10 lg:grid-cols-[1.25fr_1fr]">
        <section>
          <h2 className="border-b-2 border-ink pb-3 text-xl font-bold">Ball by ball</h2>
          {s.items.length === 0 && <p className="py-6 text-fade">Waiting for the next ball.</p>}
          <ol>
            {s.items.map((i) => i.note ? (
              <li key={i.id} className="border-b border-line py-3 text-sm font-semibold">{i.note}</li>
            ) : (
              <li key={i.id} className={`border-b border-line py-3 ${s.ai[i.id] ? `-mx-3 px-3 ${look(i)[1]}` : ""}`}>
                <div className="grid grid-cols-[3.25rem_2.75rem_1fr] items-center gap-4">
                  <span className="display text-xl text-fade">{i.over}.{i.ball}</span>
                  <BallChip ball={i} />
                  <span className={i.wicket ? "font-bold" : ""}>{i.text}</span>
                </div>
                {s.ai[i.id] && (
                  <div className={`mt-3 border-l-4 py-2 pl-4 pr-2 md:ml-[8rem] ${look(i)[0]} ${s.fresh === i.id ? "flash" : ""}`}>
                    <span className="rounded bg-ink px-2 py-0.5 text-xs font-semibold text-white">AI commentary</span>
                    <p className="mt-1.5 text-xl font-bold leading-snug">{s.ai[i.id]}</p>
                  </div>
                )}
              </li>
            ))}
          </ol>
        </section>
        <section>
          <div role="tablist" className="flex gap-6 border-b-2 border-ink">
            {TABS.map(([id, label]) => (
              <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
                className={`-mb-0.5 border-b-4 pb-2 text-xl font-bold ${tab === id ? "border-gold text-ink" : "border-transparent text-fade"}`}>{label}</button>
            ))}
          </div>
          {tab === "chat" ? <ChatPanel live={s.chat} removed={s.removed} /> : <AssistantPanel />}
        </section>
      </div>
    </main>
  );
}
