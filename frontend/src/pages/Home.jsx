import { Link } from "react-router-dom";
import { usePolled } from "../hooks/usePolled.js";

export default function Home() {
  const { data, error } = usePolled("/matches", 5000);
  if (error && !data) return <p className="p-6 text-center text-red-600">{error}</p>;
  if (!data) return <div className="mx-auto mt-4 h-40 max-w-2xl animate-pulse rounded-2xl bg-slate-200" />;

  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4">
      <h1 className="text-2xl font-extrabold text-blue-950">Krikbuzz Live</h1>
      {data.live.length === 0 && <p className="text-slate-500">No matches yet.</p>}
      {data.live.map((m) => (
        <section key={m.id} className="rounded-2xl bg-blue-950 p-5 text-white shadow">
          <p className="text-xs font-semibold tracking-wide text-green-400">● {m.status.toUpperCase()} · {m.format}</p>
          {m.scoreboard ? (
            <>
              <p className="mt-1 text-3xl font-extrabold">{m.scoreboard.batting_team} {m.scoreboard.score}</p>
              <p className="text-blue-200">{m.scoreboard.overs} overs · innings {m.scoreboard.innings}
                {m.scoreboard.target && ` · target ${m.scoreboard.target}`}</p>
            </>
          ) : <p className="mt-1">Starting soon…</p>}
          <Link to="/live" className="mt-3 inline-block rounded-lg bg-orange-500 px-4 py-2 font-semibold">View match</Link>
        </section>
      ))}
      <h2 className="font-semibold">Recent results</h2>
      {data.recent.length === 0 && <p className="text-sm text-slate-500">No finished matches yet.</p>}
      <ul className="space-y-2">
        {data.recent.map((r) => <li key={r.id} className="rounded-lg bg-white p-3 text-sm shadow-sm">{r.result}</li>)}
      </ul>
    </main>
  );
}
