import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth.js";

const link = ({ isActive }) =>
  `rounded-full px-3 py-1 text-sm ${isActive ? "bg-blue-950 text-white" : "text-blue-950"}`;

export default function Layout() {
  const { user } = useAuth();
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
      </nav>
      <Outlet />
    </>
  );
}
