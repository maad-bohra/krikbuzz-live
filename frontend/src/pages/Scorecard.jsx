import { useState } from "react";
import InningsTabs from "../components/common/InningsTabs.jsx";
import Table from "../components/common/Table.jsx";
import { usePolled } from "../hooks/usePolled.js";

export default function Scorecard() {
  const { data, error } = usePolled("/matches/demo/scorecard");
  const [picked, setPicked] = useState(null);
  if (error && !data) return <p className="p-6 text-center text-red-600">{error}</p>;
  if (!data) return <div className="mx-auto mt-4 h-48 max-w-2xl animate-pulse rounded-2xl bg-slate-200" />;
  if (!data.innings.length) return <p className="p-6 text-center text-slate-500">No balls bowled yet.</p>;

  const inn = data.innings.find((i) => i.innings === picked) ?? data.innings.at(-1);
  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4">
      <InningsTabs innings={data.innings} value={inn.innings} onChange={setPicked} />
      <h2 className="font-semibold">Batting</h2>
      <Table head={["Batter", "Status", "R", "B", "4s", "6s", "SR"]}
        rows={inn.batting.map((b) => [b.name, b.status, b.runs, b.balls, b.fours, b.sixes, b.strike_rate])} />
      <p className="text-sm">Extras: {inn.extras.total} (wd {inn.extras.wides}, nb {inn.extras.noballs}) ·
        Total {inn.total.runs}/{inn.total.wickets} in {inn.total.overs} overs</p>
      <h2 className="font-semibold">Bowling</h2>
      <Table head={["Bowler", "O", "M", "R", "W", "Econ", "Dots", "Extras"]}
        rows={inn.bowling.map((b) => [b.name, b.overs, b.maidens, b.runs, b.wickets, b.economy, b.dots, b.extras])} />
      <h2 className="font-semibold">Fall of wickets</h2>
      {inn.fall_of_wickets.length === 0
        ? <p className="text-sm text-slate-500">No wickets yet.</p>
        : <Table head={["Wkt", "Score", "Batter", "Over"]}
            rows={inn.fall_of_wickets.map((f) => [f.wicket, f.score, f.player, f.over])} />}
    </main>
  );
}
