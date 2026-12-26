import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth.js";
import { errorMessage } from "../../services/api.js";
import BallChip from "./BallChip.jsx";

const SAMPLE = [{ runs: 1 }, { runs: 4 }, { runs: 0 }, { wicket: true }, { runs: 6 }, { runs: 2 }];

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

  const field = (key, label, type = "text") => (
    <div className="mt-5">
      <label htmlFor={key} className="block text-sm font-semibold">{label}</label>
      <input id={key} type={type} required value={form[key]} onChange={set(key)}
        className="mt-1.5 h-11 w-full rounded border border-line bg-white px-3" />
    </div>
  );

  return (
    <div className="grid min-h-screen md:grid-cols-2">
      <section className="flex flex-col justify-between gap-10 bg-pitch p-6 text-white md:p-14">
        <p className="wordmark text-xl">Krikbuzz</p>
        <div>
          <h1 className="display text-[2.9rem] leading-[0.95] md:text-[5.5rem]">Call the next over before it’s bowled.</h1>
          <p className="mt-5 max-w-md text-lg text-white/75">A simulated T20 played ball by ball, with live scores, fan chat and a prediction table.</p>
        </div>
        <div className="hidden gap-3 md:flex" aria-hidden="true">
          {SAMPLE.map((b, i) => <BallChip key={i} ball={b} onDark size="sm" />)}
        </div>
      </section>
      <section className="flex items-start px-6 py-10 md:items-center md:justify-center md:px-14">
        <form onSubmit={submit} className="w-full max-w-sm">
          <h2 className="border-b-2 border-ink pb-3 text-xl font-bold">{isRegister ? "Create an account" : "Log in"}</h2>
          {isRegister && field("username", "Username")}
          {field("email", "Email", "email")}
          {field("password", "Password", "password")}
          {error && <p role="alert" className="mt-4 text-sm text-wicket">{error}</p>}
          <button disabled={busy} className="mt-6 h-11 w-full rounded bg-pitch font-semibold text-white disabled:opacity-60">
            {busy ? "Please wait" : isRegister ? "Create account" : "Log in"}
          </button>
          <p className="mt-5 text-fade">
            {isRegister ? "Already registered? " : "New here? "}
            <Link className="font-semibold text-ink underline underline-offset-4" to={isRegister ? "/login" : "/register"}>
              {isRegister ? "Log in" : "Create an account"}
            </Link>
          </p>
        </form>
      </section>
    </div>
  );
}
