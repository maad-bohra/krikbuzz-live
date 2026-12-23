export default function InningsTabs({ innings, value, onChange }) {
  return (
    <div className="mb-3 flex gap-2">
      {innings.map((i) => (
        <button key={i.innings} onClick={() => onChange(i.innings)}
          className={`rounded-lg border px-3 py-1 text-sm ${value === i.innings ? "bg-blue-950 text-white" : "bg-white"}`}>
          Innings {i.innings} · {i.total.runs}/{i.total.wickets}
        </button>
      ))}
    </div>
  );
}
