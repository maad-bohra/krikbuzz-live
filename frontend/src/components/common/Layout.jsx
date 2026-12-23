import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import PushToggle from "./PushToggle.jsx";
import { useAuth } from "../../hooks/useAuth.js";

const link = ({ isActive }) =>
  `rounded-full px-3 py-1 text-sm ${isActive ? "bg-blue-950 text-white" : "text-blue-950"}`;

export default function Layout() {
  const { user } = useAuth();
  const [offline, setOffline] = useState(!navigator.onLine);
  useEffect(() => {
    const sync = () => setOffline(!navigator.onLine);
    window.addEventListener("online", sync);
    window.addEventListener("offline", sync);
    return () => { window.removeEventListener("online", sync); window.removeEventListener("offline", sync); };
  }, []);
  return (
    <>
      <nav className="mx-auto flex max-w-2xl flex-wrap gap-2 px-4 pt-3">
        <NavLink to="/" end className={link}>Home</NavLink>
        <NavLink to="/live" className={link}>Live</NavLink>
        <NavLink to="/scorecard" className={link}>Scorecard</NavLink>
        <NavLink to="/statistics" className={link}>Statistics</NavLink>
        <NavLink to="/predictions" className={link}>Predictions</NavLink>
        <NavLink to="/leaderboard" className={link}>Leaderboard</NavLink>
        {user.role === "admin" && <NavLink to="/admin" className={link}>Admin</NavLink>}
        <PushToggle />
      </nav>
      {offline && <p role="status" className="mx-auto mt-2 max-w-2xl rounded bg-yellow-100 px-4 py-1 text-sm">You are offline. Showing the last saved data.</p>}
      <Outlet />
    </>
  );
}
