
import { Bell, ChevronDown, Building2 } from "lucide-react";
import { useAuth } from "../context/AuthContext";

function Header() {
  const { user, logout } = useAuth();
  return (
    <header className="top-header">

      <div className="hospital-selector">
        <Building2 size={18} />

        <select defaultValue="City Care Hospital">
          <option>City Care Hospital</option>
        </select>

        <ChevronDown size={15} />
      </div>

      <div className="header-right">

        <div className="notification-icon">
          <Bell size={21} />
          <span className="notification-dot"></span>
        </div>

        <div className="user-profile">
          <div className="user-avatar">{(user?.name || "AD").split(" ").map((part) => part[0]).join("").slice(0, 2)}</div>

          <div className="user-info">
            <strong>{user?.name || "Administrator"}</strong>
            <span>{user?.role || "Admin"}</span>
          </div>

          <button className="logout-button" onClick={logout} title="Sign out"><ChevronDown size={15} /></button>
        </div>

      </div>
    </header>
  );
}

export default Header;
