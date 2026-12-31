import { useEffect, useState } from "react";
import { Activity, AlertTriangle, CheckCircle2, Video, Camera, ArrowRight, Clock3 } from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";

const emptySummary = { total_events: 0, fall_alerts: 0, normal_activity: 0, today_events: 0, today_falls: 0, today_normal: 0 };

function localDayRange() {
  const now = new Date();
  const start = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1);
  return { start: start.toISOString(), end: end.toISOString() };
}

export default function DashboardPage() {
  const [summary, setSummary] = useState(emptySummary);
  const [recent, setRecent] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    const day = localDayRange();
    Promise.allSettled([api.analysisSummary(day), api.alerts({ limit: 4 })]).then(([summaryResult, alertsResult]) => {
      if (!mounted) return;
      const errors = [];
      if (summaryResult.status === "fulfilled") setSummary(summaryResult.value);
      else errors.push(summaryResult.reason.message);
      if (alertsResult.status === "fulfilled") setRecent(alertsResult.value);
      else errors.push(alertsResult.reason.message);
      setError(errors.join(" "));
    }).finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, []);

  const normalPercent = summary.today_events ? (summary.today_normal / summary.today_events) * 100 : 0;
  const chart = summary.today_events
    ? `conic-gradient(#22cc68 0 ${normalPercent}%, #ef484e ${normalPercent}% 100%)`
    : "#263d56";
  const count = (value) => loading ? "—" : value;

  return <>
    <div className="page-heading">
      <div><h1>Dashboard</h1><p>Monitoring summary</p></div>
      <span className={error ? "live-pill recording" : "live-pill"}><i />{loading ? "Loading data" : error ? "Data unavailable" : "System ready"}</span>
    </div>
    {error && <div className="inline-error" role="alert">{error}</div>}
    <div className="stats-grid">
      <div className="stat-card"><span className="stat-icon blue"><Video /></span><div><strong>{count(summary.total_events)}</strong><span>Recorded Events</span></div></div>
      <div className="stat-card"><span className="stat-icon red"><AlertTriangle /></span><div><strong>{count(summary.fall_alerts)}</strong><span>Fall Alerts</span></div></div>
      <div className="stat-card"><span className="stat-icon green"><CheckCircle2 /></span><div><strong>{count(summary.normal_activity)}</strong><span>Normal Activity</span></div></div>
    </div>
    <div className="dashboard-columns">
      <section className="panel activity-panel">
        <div className="panel-title"><h2>Today’s Activity</h2><span className="muted">Based on local-day event timestamps</span></div>
        <div className="activity-body">
          <div className="donut" style={{ background: chart }}><div><strong>{count(summary.today_events)}</strong><span>Events today</span></div></div>
          <div className="legend"><span><i className="green-dot" /> Normal ({count(summary.today_normal)})</span><span><i className="red-dot" /> Fall ({count(summary.today_falls)})</span></div>
        </div>
      </section>
      <section className="panel quick-panel">
        <h2>Quick Actions</h2>
        <Link className="primary-button" to="/video-analysis"><Video size={17} /> Analyze Video</Link>
        <Link className="purple-button" to="/live-monitoring"><Camera size={17} /> Start Live Monitoring</Link>
        <div className="model-note"><Activity size={16} /> Predictions use the local mock model.</div>
      </section>
    </div>
    <section className="panel recent-panel">
      <div className="panel-title"><h2>Recent Alerts</h2><Link to="/alerts" className="text-link">View All <ArrowRight size={15} /></Link></div>
      <div className="recent-list">
        {!loading && recent.length === 0 && !error && <p className="empty-state">No recorded activity yet.</p>}
        {recent.map((item) => <div className="recent-row" key={item.id}>
          <span className={item.type === "Fall Detected" ? "event-icon danger" : "event-icon safe"}>{item.type === "Fall Detected" ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />}</span>
          <strong>{item.type}</strong><span className="recent-time"><Clock3 size={14} />{new Date(item.created_at).toLocaleString()}</span>
        </div>)}
      </div>
    </section>
  </>;
}
