import { useState } from "react";
import Table from "../components/common/Table.jsx";
import { usePolled } from "../hooks/usePolled.js";
import api, { errorMessage } from "../services/api.js";

const ACTIONS = ["start", "pause", "resume", "stop", "reset"];
const btn = "rounded border px-2 py-0.5 text-xs";

function Section({ title, children }) {
  return <section className="space-y-2"><h2 className="font-semibold">{title}</h2>{children}</section>;
}

export default function AdminDashboard() {
  const stats = usePolled("/admin/stats", 5000);
  const matches = usePolled("/admin/matches", 5000);
  const users = usePolled("/admin/users/activity", 10000);
  const chat = usePolled("/admin/chat/recent", 5000);
  const moderation = usePolled("/admin/moderation", 10000);
  const [message, setMessage] = useState("");
  const [created, setCreated] = useState(null);  // result of the last "Create match" click, shown beside the form
  const [form, setForm] = useState({ team_a_name: "", team_a_abbr: "", team_b_name: "", team_b_abbr: "" });

  const act = async (request, ...refresh) => {
    setMessage("");
    try { await request(); } catch (err) { setMessage(errorMessage(err)); }
    refresh.forEach((r) => r.reload());
  };
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const s = stats.data;
  const cards = s && [
    ["WebSockets", s.websocket_connections], ["Live matches", s.active_matches], ["Users", s.users],
    ["Predictions", s.predictions], ["Chat messages", s.chat_messages], ["Database", s.health.database],
    ["Redis", s.health.redis], ["AI", s.ai.configured ? (s.ai.last_error > (s.ai.last_ok ?? 0) ? "errors" : "on") : "off"],
  ];

  return (
    <main className="mx-auto max-w-2xl space-y-6 p-4">
      <h1 className="text-xl font-bold text-blue-950">Admin dashboard</h1>
      {message && <p role="alert" className="rounded bg-red-50 p-2 text-sm text-red-700">{message}</p>}

      <Section title="System">
        {s && (
          <>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {cards.map(([label, value]) => (
                <div key={label} className="rounded-xl bg-white p-3 shadow-sm">
                  <p className="text-xs text-slate-500">{label}</p>
                  <p className={`font-bold ${value === "down" || value === "errors" ? "text-red-600" : ""}`}>{value}</p>
                </div>
              ))}
            </div>
            <p className="text-sm text-slate-600">Simulator: {Object.entries(s.simulator).map(([m, v]) => `${m} ${v}`).join(", ") || "no live matches"}</p>
          </>
        )}
      </Section>

      <Section title="Matches">
        {matches.data && (
          <Table head={["Match", "Status", "Controls"]} rows={matches.data.map((m) => [
            m.id, `${m.status}${m.instance_status ? ` · ${m.instance_status}` : ""}`,
            <span className="flex gap-1" key={m.id}>
              {ACTIONS.map((a) => (
                <button key={a} className={btn} onClick={() => act(() => api.post(`/admin/matches/${m.id}/${a}`), matches, stats)}>{a}</button>
              ))}
            </span>])} />
        )}
        <form className="grid grid-cols-2 gap-2 rounded-xl bg-white p-3 shadow-sm"
          onSubmit={async (e) => {
            e.preventDefault();
            setCreated(null);
            try {
              const res = await api.post("/admin/matches", form);
              setCreated({ ok: true, text: `Created match ${res.data.match_id}. It is scheduled: press start in the table above to begin it.` });
              setForm({ team_a_name: "", team_a_abbr: "", team_b_name: "", team_b_abbr: "" });
              matches.reload();
            } catch (err) {
              setCreated({ ok: false, text: errorMessage(err) });
            }
          }}>
          {[["team_a_name", "Team A name", 2, 60], ["team_a_abbr", "Short code (2-5 letters)", 2, 5],
            ["team_b_name", "Team B name", 2, 60], ["team_b_abbr", "Short code (2-5 letters)", 2, 5]].map(([k, label, min, max]) => (
            <input key={k} required minLength={min} maxLength={max} aria-label={label} placeholder={label} value={form[k]}
              onChange={set(k)} className="rounded border px-2 py-1 text-sm" />
          ))}
          <button className="col-span-2 rounded bg-blue-950 py-1.5 text-sm text-white">Create match</button>
          {created && <p role={created.ok ? "status" : "alert"} className={`col-span-2 text-sm ${created.ok ? "text-green-700" : "text-red-700"}`}>{created.text}</p>}
        </form>
      </Section>

      <Section title="Users">
        {users.data && (
          <Table head={["User", "Role", "Pts", "Predictions", "Messages", ""]} rows={users.data.map((u) => [
            u.username, u.role, u.total_points, u.predictions, u.messages,
            <span className="flex gap-1" key={u.id}>
              <button className={btn} onClick={() => act(() => api.patch(`/admin/users/${u.id}`, { role: u.role === "admin" ? "fan" : "admin" }), users)}>
                make {u.role === "admin" ? "fan" : "admin"}</button>
              <button className={btn} onClick={() => act(() => api.post(`/admin/users/${u.id}/revoke`), users)}>log out</button>
            </span>])} />
        )}
      </Section>

      <Section title="Chat moderation">
        <p className="text-sm text-slate-600">Rejected messages so far: {moderation.data?.rejected_total ?? 0}</p>
        {chat.data && (
          <Table head={["User", "Message", ""]} rows={chat.data.slice(0, 15).map((m) => [
            m.user, m.is_deleted ? <s key={m.id}>{m.message}</s> : m.message,
            m.is_deleted ? "removed" : <button key={m.id} className={btn} onClick={() => act(() => api.delete(`/admin/chat/${m.id}`), chat)}>remove</button>])} />
        )}
        {moderation.data?.items.length > 0 && (
          <Table head={["Blocked user", "Message", "Reason"]}
            rows={moderation.data.items.slice(0, 8).map((m) => [m.user, m.message, m.reason])} />
        )}
      </Section>
    </main>
  );
}
