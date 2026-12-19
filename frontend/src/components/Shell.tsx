import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { auth, type Notification, type Role } from "../api";
import { useAuth } from "../auth/AuthContext";
import { Icon, type IconName } from "./icons";
import { Avatar, Badge, label, timeAgo } from "./ui";

type NavEntry = { to: string; label: string; icon: IconName; end?: boolean } | { section: string };

const NAV: Record<Role, NavEntry[]> = {
  seeker: [
    { to: "/seeker", label: "My matches", icon: "sparkles", end: true },
    { to: "/seeker/applications", label: "My applications", icon: "briefcase" },
    { to: "/seeker/requests", label: "Contact requests", icon: "mail" },
    { section: "Profile" },
    { to: "/seeker/cv", label: "CV and skills", icon: "file" },
    { to: "/seeker/profile", label: "Settings", icon: "settings" },
  ],
  company: [
    { to: "/company", label: "Overview", icon: "home", end: true },
    { to: "/company/jobs", label: "Jobs", icon: "briefcase" },
    { to: "/company/requests", label: "Contact requests", icon: "mail" },
    { section: "Account" },
    { to: "/company/profile", label: "Company profile", icon: "building" },
  ],
  admin: [
    { to: "/admin", label: "Overview", icon: "home", end: true },
    { to: "/admin/companies", label: "Companies", icon: "building" },
    { to: "/admin/users", label: "Users", icon: "users" },
    { to: "/admin/jobs", label: "Jobs and applications", icon: "briefcase" },
    { section: "Data quality" },
    { to: "/admin/duplicates", label: "Duplicate check", icon: "copy" },
    { to: "/admin/taxonomy", label: "Skill taxonomy", icon: "graph" },
    { to: "/admin/audit", label: "Audit log", icon: "list" },
    { section: "Simulation Lab" },
    { to: "/admin/map", label: "Algorithm map", icon: "layers" },
    { to: "/admin/walkthrough", label: "Match walkthrough", icon: "route" },
    { to: "/admin/lab", label: "Algorithms", icon: "flask" },
    { to: "/admin/scenarios", label: "Scenarios", icon: "merge" },
    { to: "/admin/benchmarks", label: "Benchmarks", icon: "chart" },
  ],
};

const ROLE_LABEL: Record<Role, string> = { seeker: "Job seeker", company: "Company", admin: "Administrator" };

export default function Shell() {
  const { user } = useAuth();
  const location = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);
  if (!user) return null;
  return (
    <div className="shell">
      <aside className="sidebar">
        <Link to="/" className="sidebar-brand" style={{ color: "inherit", textDecoration: "none" }}>
          <span className="logo">
            <Icon name="check" size={18} strokeWidth={3} />
          </span>
          <span>
            <div className="name">JobMatch</div>
            <div className="sub">SWEG5012 · Algorithms</div>
          </span>
        </Link>
        <nav aria-label="Main">
          {NAV[user.role].map((item, i) =>
            "section" in item ? (
              <div key={i} className="nav-section t-overline">
                {item.section}
              </div>
            ) : (
              <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}>
                <Icon name={item.icon} size={18} />
                {item.label}
              </NavLink>
            ),
          )}
        </nav>
        <UserMenu />
      </aside>
      <div className="main">
        <div className="topbar">
          <span className="t-small muted">{ROLE_LABEL[user.role]} area</span>
          {user.role === "company" && user.company?.status === "pending" && <Badge tone="warning">Awaiting verification</Badge>}
          <span className="spacer" />
          <Notifications />
        </div>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function UserMenu() {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  if (!user) return null;
  const settings = user.role === "seeker" ? "/seeker/profile" : user.role === "company" ? "/company/profile" : null;
  return (
    <div className="sidebar-footer" ref={ref} style={{ position: "relative" }}>
      {open && (
        <div className="menu" role="menu">
          {settings && (
            <Link to={settings} onClick={() => setOpen(false)} role="menuitem">
              <Icon name="settings" size={16} /> Settings
            </Link>
          )}
          <button role="menuitem" onClick={() => signOut()}>
            <Icon name="logout" size={16} /> Sign out
          </button>
        </div>
      )}
      <button className="user-chip" style={{ width: "100%", border: 0, background: "none", cursor: "pointer", textAlign: "left" }} onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}>
        <Avatar name={user.name} />
        <span className="who">
          <div className="strong t-small">{user.name}</div>
          <div className="t-caption muted">{user.email}</div>
        </span>
        <Icon name="more" size={16} />
      </button>
    </div>
  );
}

function Notifications() {
  const { user, refresh } = useAuth();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[] | null>(null);
  const ref = useRef<HTMLDivElement>(null);
  const navigate = useNavigate();
  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  // poll the unread count every minute so new events show up without a reload
  useEffect(() => {
    const t = window.setInterval(() => void refresh(), 60_000);
    return () => window.clearInterval(t);
  }, [refresh]);
  const toggle = async () => {
    const next = !open;
    setOpen(next);
    if (next) {
      setItems(await auth.notifications());
      if (user?.unread_notifications) {
        await auth.markRead();
        void refresh();
      }
    }
  };
  const unread = user?.unread_notifications ?? 0;
  return (
    <div ref={ref} style={{ position: "relative" }}>
      <button className="icon-btn ghost" aria-label={`Notifications, ${unread} unread`} onClick={toggle}>
        <Icon name="bell" size={18} />
        {unread > 0 && <span className="dot">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="popover">
          <div className="head">
            <span className="strong" style={{ flex: 1 }}>
              Notifications
            </span>
          </div>
          <div className="list">
            {items === null ? (
              <div className="center-pad">
                <span className="spinner" />
              </div>
            ) : items.length === 0 ? (
              <div className="center-pad t-small muted">Nothing new yet.</div>
            ) : (
              items.map((n) => (
                <a
                  key={n.id}
                  href={n.link ?? "#"}
                  className={`notice ${n.read ? "" : "unread"}`}
                  onClick={(e) => {
                    e.preventDefault();
                    setOpen(false);
                    if (n.link) navigate(n.link);
                  }}
                >
                  <div>{n.text}</div>
                  <div className="t-caption muted" style={{ marginTop: 2 }}>
                    {label(timeAgo(n.created_at))}
                  </div>
                </a>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
