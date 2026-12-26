import { Link } from "react-router-dom";
import { usePolled } from "../hooks/usePolled.js";

const day = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "");

export default function Home() {
  const { data, error } = usePolled("/matches", 5000);
  const live = data?.live.find((m) => m.scoreboard);
  const board = live?.scoreboard;

  return (
    <main>
      <section className="bg-pitch text-white">
        <div className="mx-auto max-w-5xl px-5 pb-14 pt-12">
          {!data && !error && <div className="h-64 animate-pulse rounded bg-white/10" />}
          {error && !data && <p role="alert">Could not load the match. Check that the server is running.</p>}
          {data && !board && <p className="text-xl font-semibold">No match is live right now.</p>}
          {board && (
            <>
              <p className="text-sm text-white/70">T20 match, {live.status === "live" ? "live now" : live.status}</p>
              <h1 className="mt-4 text-3xl font-bold">{board.batting_team}</h1>
              <p className="display mt-1 text-[7rem] leading-[0.85] text-gold md:text-[11rem]">{board.score}</p>
              <p className="mt-5 text-white/70">
                {board.overs} overs, innings {board.innings}{board.target ? `, chasing ${board.target}` : ""}
              </p>
              <Link to="/live" className="mt-8 inline-block rounded bg-gold px-5 py-3 font-semibold text-ink">Watch ball by ball</Link>
            </>
          )}
        </div>
      </section>
      <section className="mx-auto max-w-5xl px-5 py-10">
        <h2 className="border-b-2 border-ink pb-3 text-xl font-bold">Recent results</h2>
        {data?.recent.length === 0 && <p className="py-5 text-fade">No finished matches yet. Results appear here when a match ends.</p>}
        <ul>
          {data?.recent.map((r) => (
            <li key={r.id} className="flex justify-between gap-4 border-b border-line py-4">
              <span className="font-semibold">{r.result}</span>
              <span className="text-sm text-fade">{day(r.completed_at)}</span>
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
