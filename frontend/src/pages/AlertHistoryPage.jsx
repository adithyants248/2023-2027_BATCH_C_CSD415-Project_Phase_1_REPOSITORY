import { useEffect, useMemo, useState } from "react";
import { CalendarDays, Filter, AlertTriangle, CheckCircle2, RotateCcw } from "lucide-react";
import { api } from "../services/api";

function localDateKey(value) {
  const date = new Date(value);
  if (Number.isNaN(date.valueOf())) return "";
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export default function AlertHistoryPage() {
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState("All Events");
  const [dateFilter, setDateFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    const filters = {};
    if (filter !== "All Events") filters.event_type = filter;
    if (dateFilter) {
      const start = new Date(`${dateFilter}T00:00:00`);
      const end = new Date(start);
      end.setDate(end.getDate() + 1);
      filters.start = start.toISOString();
      filters.end = end.toISOString();
    }
    setLoading(true);
    setError("");
    api.alerts(filters)
      .then((records) => { if (mounted) setItems(records); })
      .catch((requestError) => { if (mounted) setError(requestError.message); })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, [filter, dateFilter]);

  const filtered = useMemo(() => items.filter((item) => {
    const matchesType = filter === "All Events" || item.type === filter;
    const matchesDate = !dateFilter || localDateKey(item.created_at) === dateFilter;
    return matchesType && matchesDate;
  }), [items, filter, dateFilter]);

  function clearFilters() {
    setFilter("All Events");
    setDateFilter("");
  }

  const hasFilters = filter !== "All Events" || Boolean(dateFilter);

  return <>
    <div className="page-heading"><div><h1>Alert History</h1><p>Record of detected fall events</p></div></div>
    {error && <div className="inline-error" role="alert">{error}</div>}
    <section className="panel alerts-panel">
      <div className="filters">
        <label className="select-filter date-filter"><CalendarDays size={17} /><span>Date</span><input aria-label="Filter alerts by date" type="date" value={dateFilter} onChange={(event) => setDateFilter(event.target.value)} /></label>
        <label className="select-filter"><Filter size={16} /><select aria-label="Filter alerts by event" value={filter} onChange={(event) => setFilter(event.target.value)}><option>All Events</option><option>Fall Detected</option><option>Normal Activity</option></select></label>
        {hasFilters && <button className="secondary-button clear-filter" onClick={clearFilters}><RotateCcw size={15} /> Clear filters</button>}
      </div>
      <div className="table-wrap">
        {loading ? <div className="empty-state">Loading alert history…</div> : <>
          <table><thead><tr><th>#</th><th>Event</th><th>Confidence</th><th>Time</th><th>Source</th></tr></thead>
            <tbody>{filtered.map((item, index) => <tr className={item.type === "Fall Detected" ? "fall-row" : "normal-row"} key={item.id}>
              <td>{index + 1}</td>
              <td><span className={item.type === "Fall Detected" ? "table-event fall" : "table-event normal"}>{item.type === "Fall Detected" ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />}{item.type}</span></td>
              <td>{Number(item.confidence).toFixed(2)}</td>
              <td>{new Date(item.created_at).toLocaleString()}</td>
              <td>{item.source || "—"}</td>
            </tr>)}</tbody>
          </table>
          {filtered.length === 0 && !error && <div className="empty-state">{items.length === 0 ? "No events have been recorded yet." : "No events match these filters."}</div>}
        </>}
      </div>
      <p className="table-note">Events are held in memory by the demo backend and reset when it restarts.</p>
    </section>
  </>;
}
