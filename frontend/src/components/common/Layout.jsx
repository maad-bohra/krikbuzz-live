import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth.js";
import PushToggle from "./PushToggle.jsx";

const LINKS = [["/", "Home"], ["/live", "Live"], ["/scorecard", "Scorecard"], ["/statistics", "Statistics"],
  ["/predictions", "Predictions"], ["/leaderboard", "Leaderboard"]];

const tab = ({ isActive }) =>
  `whitespace-nowrap border-b-[3px] pb-2 text-[15px] font-semibold ${isActive ? "border-gold text-white" : "border-transparent text-white/70 hover:text-white"}`;

export default function Layout() {
  const { user, logout } = useAuth();
  const [offline, setOffline] = useState(!navigator.onLine);
  useEffect(() => {
    const sync = () => setOffline(!navigator.onLine);
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    return () => { window.removeEventListener("online", sync); window.removeEventListener("offline", sync); };
  }, []);

  return (
    <>
      <header className="border-b border-white/20 bg-pitch text-white">
        <div className="mx-auto max-w-5xl px-5 pt-5">
          <div className="flex items-center justify-between gap-3">
            <NavLink to="/" className="wordmark text-xl">Krikbuzz</NavLink>
            <div className="flex items-center gap-3 text-sm">
              <PushToggle />
              <span className="hidden text-white/70 sm:inline">{user.username}</span>
              <button onClick={logout} className="font-bold">Log out</button>
            </div>
          </div>
          <nav aria-label="Main" className="mt-4 flex gap-6 overflow-x-auto">
            {LINKS.map(([to, label]) => <NavLink key={to} to={to} end={to === "/"} className={tab}>{label}</NavLink>)}
            {user.role === "admin" && <NavLink to="/admin" className={tab}>Admin</NavLink>}
          </nav>
        </div>
      </header>
      {offline && <p role="status" className="bg-gold px-5 py-1.5 text-center text-sm font-semibold">You are offline. Showing the last saved data.</p>}
      <Outlet />
    </>
  );
}
