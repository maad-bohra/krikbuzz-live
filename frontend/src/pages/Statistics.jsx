import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import InningsTabs from "../components/common/InningsTabs.jsx";
import { usePolled } from "../hooks/usePolled.js";

const colours = ["#1e3a8a", "#f97316"];

function Card({ title, children }) {
  return (
    <section className="rounded-2xl bg-white p-3 shadow-sm">
      <h2 className="mb-2 text-sm font-semibold">{title}</h2>
      <div className="h-56">{children}</div>
    </section>
  );
}

export default function Statistics() {
  const { data, error } = usePolled("/matches/demo/statistics");
  const [picked, setPicked] = useState(null);
  if (error && !data) return <p className="p-6 text-center text-red-600">{error}</p>;
  if (!data) return <div className="mx-auto mt-4 h-48 max-w-2xl animate-pulse rounded-2xl bg-slate-200" />;
  if (!data.innings.length) return <p className="p-6 text-center text-slate-500">No balls bowled yet.</p>;

  const inn = data.innings.find((i) => i.innings === picked) ?? data.innings.at(-1);
  const progress = Array.from({ length: 20 }, (_, k) => {
    const row = { over: k + 1 };
    data.innings.forEach((i) => {
      const found = i.runs_per_over.find((o) => o.over === k + 1);
      if (found) row[`Innings ${i.innings}`] = found.cumulative;
    });
    return row;
  });
  const s = inn.summary;

  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4">
      <InningsTabs innings={data.innings} value={inn.innings} onChange={setPicked} />
      <div className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
        {[["Boundary balls", `${s.boundary_pct}%`], ["Dot balls", `${s.dot_pct}%`],
          ["Powerplay", `${s.powerplay.runs}/${s.powerplay.wickets}`],
          ["Top scorer", s.highest_scorer ? `${s.highest_scorer.name} ${s.highest_scorer.runs}` : "-"]].map(([label, value]) => (
          <div key={label} className="rounded-xl bg-white p-3 shadow-sm">
            <p className="text-xs text-slate-500">{label}</p><p className="font-bold">{value}</p>
          </div>
        ))}
      </div>
      <Card title="Runs and wickets per over">
        <ResponsiveContainer>
          <BarChart data={inn.runs_per_over}>
            <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="over" /><YAxis allowDecimals={false} />
            <Tooltip /><Legend />
            <Bar dataKey="runs" fill="#1e3a8a" /><Bar dataKey="wickets" fill="#dc2626" />
          </BarChart>
        </ResponsiveContainer>
      </Card>
      <Card title="Score progression">
        <ResponsiveContainer>
          <LineChart data={progress}>
            <CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="over" /><YAxis /><Tooltip /><Legend />
            {data.innings.map((i, k) => (
              <Line key={i.innings} dataKey={`Innings ${i.innings}`} stroke={colours[k]} dot={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </main>
  );
}
