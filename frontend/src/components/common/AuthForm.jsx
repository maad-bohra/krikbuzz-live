import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth.js";
import { errorMessage } from "../../services/api.js";

export default function AuthForm({ mode }) {
  const isRegister = mode === "register";
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (isRegister) await register(form.username, form.email, form.password);
      else await login(form.email, form.password);
      navigate("/");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const input = "w-full rounded-lg border border-slate-300 px-3 py-2";
  return (
    <main className="mx-auto mt-16 max-w-sm px-4">
      <h1 className="mb-6 text-center text-2xl font-bold text-blue-950">Krikbuzz Live</h1>
      <form onSubmit={submit} className="space-y-3 rounded-2xl bg-white p-6 shadow">
        {isRegister && (
          <input className={input} placeholder="Username" value={form.username} onChange={set("username")} required />
        )}
        <input className={input} type="email" placeholder="Email" value={form.email} onChange={set("email")} required />
        <input className={input} type="password" placeholder="Password" value={form.password} onChange={set("password")} required />
        {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
        <button disabled={busy} className="w-full rounded-lg bg-blue-950 py-2 font-semibold text-white disabled:opacity-50">
          {busy ? "Please wait…" : isRegister ? "Create account" : "Log in"}
        </button>
        <p className="text-center text-sm text-slate-500">
          {isRegister ? <Link to="/login">Already registered? Log in</Link> : <Link to="/register">New here? Create an account</Link>}
        </p>
      </form>
    </main>
  );
}
