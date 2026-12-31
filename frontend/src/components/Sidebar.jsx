import {
  LayoutDashboard,
  Video,
  Camera,
  Bell,
  Settings,
  HeartPulse,
} from "lucide-react";

import { NavLink } from "react-router-dom";

const menuItems = [
  { name: "Dashboard", path: "/", icon: LayoutDashboard },
  { name: "Video Analysis", path: "/video-analysis", icon: Video },
  { name: "Live Monitoring", path: "/live-monitoring", icon: Camera },
  { name: "Alert History", path: "/alerts", icon: Bell },
  { name: "Settings", path: "/settings", icon: Settings },
];

function Sidebar() {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <HeartPulse size={30} />
        </div>

        <div>
          <h2>Sookshma</h2>
          <h2>Dharshini AI</h2>
          <span>Elderly Fall Detection</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        {menuItems.map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/"}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              <Icon size={19} />
              <span>{item.name}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <span>AI-Powered Monitoring</span>
        <small>Version 1.0</small>
      </div>
    </aside>
  );
}

export default Sidebar;
