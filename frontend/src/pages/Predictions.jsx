import { useState } from "react";
import Table from "../components/common/Table.jsx";
import { usePolled } from "../hooks/usePolled.js";
import api, { errorMessage } from "../services/api.js";

export default function Predictions() {
  const current = usePolled("/matches/demo/predictions/current", 3000);
  const history = usePolled("/users/me/predictions", 5000);
  const [message, setMessage] = useState("");
  const c = current.data;

  const submit = async (category) => {
    setMessage("");
    try {
      await api.post("/matches/demo/predictions", { target_over: c.target_over, category });
      setMessage("Prediction saved!");
    } catch (err) {
      setMessage(errorMessage(err));
    }
    current.reload();
    history.reload();
  };

  if (!c) return <div className="mx-auto mt-4 h-40 max-w-2xl animate-pulse rounded-2xl bg-slate-200" />;
  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4">
      <section className="rounded-2xl bg-white p-5 shadow-sm">
        {c.open ? (
          <>
            <h1 className="font-bold">How many runs in over {c.target_over + 1}?</h1>
            <p className="text-sm text-slate-500">Closes when the first ball of the over is bowled. Exact pick 10 points, neighbouring range 3.</p>
            <div className="mt-3 grid grid-cols-3 gap-2">
              {c.categories.map((cat) => (
                <button key={cat} disabled={!!c.mine} onClick={() => submit(cat)}
                  className={`rounded-xl border py-3 font-semibold disabled:opacity-60 ${c.mine === cat ? "bg-blue-950 text-white" : "bg-slate-50"}`}>
                  {cat}
                </button>
              ))}
            </div>
            {c.mine && <p className="mt-2 text-sm text-green-700">Your pick: {c.mine}</p>}
          </>
        ) : (
          <p className="text-slate-600">Predictions are closed right now. The next over will open soon.</p>
        )}
        {message && <p role="status" className="mt-2 text-sm">{message}</p>}
      </section>

      <h2 className="font-semibold">Your predictions · {history.data?.total_points ?? 0} points</h2>
      {history.data?.items.length === 0 && <p className="text-sm text-slate-500">No predictions yet.</p>}
      {history.data?.items.length > 0 && (
        <Table head={["Over", "Pick", "Actual", "Points", "Status"]}
          rows={history.data.items.map((p) => [p.over, p.predicted, p.actual ?? "-", p.points, p.status])} />
      )}
    </main>
  );
}
