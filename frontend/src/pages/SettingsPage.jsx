import { useEffect, useState } from "react";
import { Settings as SettingsIcon, Camera, SlidersHorizontal, UserRound, Building2, Save, Check } from "lucide-react";
import { api } from "../services/api";

const initialSettings = { threshold: 0.7, verification_seconds: 2.5, alerts_enabled: true, save_history: true };

export default function SettingsPage() {
  const [section, setSection] = useState("General");
  const [settings, setSettings] = useState(initialSettings);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let mounted = true;
    api.settings()
      .then((value) => { if (mounted) setSettings(value); })
      .catch((requestError) => { if (mounted) setError(requestError.message); })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, []);

  async function save() {
    if (saving || loading) return;
    setSaving(true);
    setSaved(false);
    setError("");
    try {
      setSettings(await api.saveSettings(settings));
      setSaved(true);
      setTimeout(() => setSaved(false), 2200);
    } catch (requestError) {
      setError(requestError.message || "Settings could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  const tabs = [["General", SettingsIcon], ["Camera", Camera], ["Detection", SlidersHorizontal], ["Profile", UserRound], ["Hospital", Building2]];
  const detectionSection = section === "General" || section === "Detection";

  return <>
    <div className="page-heading"><div><h1>Settings</h1><p>Configure system and detection options</p></div></div>
    {error && <div className="inline-error" role="alert">{error}</div>}
    <section className="settings-layout panel">
      <nav className="settings-nav">{tabs.map(([name, Icon]) => <button className={section === name ? "settings-tab active" : "settings-tab"} key={name} onClick={() => setSection(name)}><Icon size={17} />{name}</button>)}</nav>
      <div className="settings-content">
        <h2>{section} Settings</h2>
        {loading ? <div className="empty-state">Loading settings…</div> : detectionSection ? <>
          <label className="range-setting"><span>Fall Confidence Threshold<output>{Number(settings.threshold).toFixed(2)}</output></span><input type="range" min="0.4" max="0.95" step="0.01" value={settings.threshold} onChange={(event) => setSettings({ ...settings, threshold: Number(event.target.value) })} /></label>
          <label className="range-setting"><span>Verification Time (seconds)<output>{Number(settings.verification_seconds).toFixed(1)}</output></span><input type="range" min="1" max="5" step="0.1" value={settings.verification_seconds} onChange={(event) => setSettings({ ...settings, verification_seconds: Number(event.target.value) })} /></label>
          <div className="toggle-row"><span>Enable Alerts<small>Show fall detection alerts in this workspace</small></span><button role="switch" aria-label="Enable alerts" aria-checked={settings.alerts_enabled} className={settings.alerts_enabled ? "toggle on" : "toggle"} onClick={() => setSettings({ ...settings, alerts_enabled: !settings.alerts_enabled })} /></div>
          <div className="toggle-row"><span>Save Detection History<small>Keep events in the demo backend session</small></span><button role="switch" aria-label="Save detection history" aria-checked={settings.save_history} className={settings.save_history ? "toggle on" : "toggle"} onClick={() => setSettings({ ...settings, save_history: !settings.save_history })} /></div>
          <button className="primary-button save-button" onClick={save} disabled={saving}>{saved ? <Check size={17} /> : <Save size={17} />}{saving ? "Saving…" : saved ? "Saved" : "Save Changes"}</button>
        </> : section === "Camera" ? <div className="settings-info"><Camera /><div><b>Browser camera access</b><p>Live monitoring requests camera permission only after you start a session. No camera stream is uploaded.</p></div></div> : section === "Profile" ? <div className="settings-info"><UserRound /><div><b>Demo administrator</b><p>Profile and role management can connect to a hospital identity provider in a future integration.</p></div></div> : <div className="settings-info"><Building2 /><div><b>City Care Hospital</b><p>Hospital selector and integration boundary are ready for a future management system connection.</p></div></div>}
      </div>
    </section>
  </>;
}
