import Table from "../components/common/Table.jsx";
import { useAuth } from "../hooks/useAuth.js";
import { usePolled } from "../hooks/usePolled.js";

export default function Leaderboard() {
  const { user } = useAuth();
  const { data, error } = usePolled("/leaderboard?limit=50", 5000);
  if (error && !data) return <p className="p-6 text-center text-red-600">{error}</p>;
  if (!data) return <div className="mx-auto mt-4 h-40 max-w-2xl animate-pulse rounded-2xl bg-slate-200" />;
  if (!data.items.length) return <p className="p-6 text-center text-slate-500">No scored predictions yet. Make one!</p>;

  return (
    <main className="mx-auto max-w-2xl space-y-4 p-4">
      <div className="grid grid-cols-3 gap-2">
        {data.items.slice(0, 3).map((r) => (
          <div key={r.rank} className="rounded-2xl bg-blue-950 p-3 text-center text-white">
            <p className="text-xs text-orange-300">#{r.rank}</p>
            <p className="truncate font-bold">{r.username}</p>
            <p className="text-lg">{r.points}</p>
          </div>
        ))}
      </div>
      <Table head={["#", "User", "Pts", "Played", "Exact", "Near", "Acc %", "Streak"]}
        rows={data.items.map((r) => {
          const me = r.username === user.username;
          return [me ? `▶ ${r.rank}` : r.rank, me ? `${r.username} (you)` : r.username, r.points,
            r.predictions, r.correct, r.adjacent, r.accuracy, r.streak];
        })} />
    </main>
  );
}
