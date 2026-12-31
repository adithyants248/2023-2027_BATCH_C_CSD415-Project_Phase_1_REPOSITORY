import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import VideoAnalysisPage from "./pages/VideoAnalysisPage";
import LiveMonitoringPage from "./pages/LiveMonitoringPage";
import AlertHistoryPage from "./pages/AlertHistoryPage";
import SettingsPage from "./pages/SettingsPage";
import "./App.css";

function ProtectedApp() {
  const { user, loading } = useAuth();
  if (loading) return <div className="loading-screen">Loading Sookshma Dharshini AI…</div>;
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route element={user ? <Layout /> : <Navigate to="/login" replace />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/video-analysis" element={<VideoAnalysisPage />} />
        <Route path="/live-monitoring" element={<LiveMonitoringPage />} />
        <Route path="/alerts" element={<AlertHistoryPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return <BrowserRouter><AuthProvider><ProtectedApp /></AuthProvider></BrowserRouter>;
}
