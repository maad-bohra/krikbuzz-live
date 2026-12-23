import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/common/Layout.jsx";
import ProtectedRoute from "./components/common/ProtectedRoute.jsx";
import Home from "./pages/Home.jsx";
import AdminDashboard from "./pages/AdminDashboard.jsx";
import AdminRoute from "./components/common/AdminRoute.jsx";
import Leaderboard from "./pages/Leaderboard.jsx";
import LiveMatch from "./pages/LiveMatch.jsx";
import Login from "./pages/Login.jsx";
import Predictions from "./pages/Predictions.jsx";
import Register from "./pages/Register.jsx";
import Scorecard from "./pages/Scorecard.jsx";
import Statistics from "./pages/Statistics.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/live" element={<LiveMatch />} />
          <Route path="/scorecard" element={<Scorecard />} />
          <Route path="/statistics" element={<Statistics />} />
          <Route path="/predictions" element={<Predictions />} />
          <Route path="/leaderboard" element={<Leaderboard />} />
          <Route element={<AdminRoute />}>
            <Route path="/admin" element={<AdminDashboard />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
