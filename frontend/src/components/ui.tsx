// Components that mirror the Figma component library.

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type ReactNode,
} from "react";
import { Link } from "react-router-dom";
import { shared, type AppStatus, type CompanyStatus, type ContactStatus, type JobStatus, type SkillRef } from "../api";
import { Icon, type IconName } from "./icons";

// ------------------------------------------------------------------ buttons
type ButtonStyle = "primary" | "secondary" | "ghost" | "danger";

export function Button({
  variant = "secondary",
  size,
  icon,
  busy,
  block,
  children,
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonStyle; size?: "sm"; icon?: IconName; busy?: boolean; block?: boolean }) {
  return (
    <button className={`btn ${variant} ${size ?? ""} ${block ? "block" : ""} ${className}`} disabled={busy || rest.disabled} {...rest}>
      {busy ? <span className="spinner" style={{ width: 14, height: 14 }} /> : icon && <Icon name={icon} size={size ? 14 : 16} />}
      {children}
    </button>
  );
}

export function ButtonLink({ to, variant = "secondary", size, icon, children }: { to: string; variant?: ButtonStyle; size?: "sm"; icon?: IconName; children: ReactNode }) {
  return (
    <Link to={to} className={`btn ${variant} ${size ?? ""}`}>
      {icon && <Icon name={icon} size={size ? 14 : 16} />}
      {children}
    </Link>
  );
}

export function IconButton({
  icon,
  label,
  variant,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { icon: IconName; label: string; variant?: "ghost" | "primary" }) {
  return (
    <button className={`icon-btn ${variant ?? ""}`} title={label} aria-label={label} {...rest}>
      <Icon name={icon} size={16} />
    </button>
  );
}

// ------------------------------------------------------------------- badges
export type Tone = "neutral" | "brand" | "success" | "warning" | "danger" | "info" | "highlight";

export function Badge({ tone = "neutral", children, icon }: { tone?: Tone; children: ReactNode; icon?: IconName }) {
  return (
    <span className={`badge ${tone === "neutral" ? "" : tone}`}>
      {icon && <Icon name={icon} size={12} />}
      {children}
    </span>
  );
}

const APP_TONE: Record<AppStatus, Tone> = {
  applied: "info",
  viewed: "neutral",
  shortlisted: "brand",
  interview: "highlight",
  offered: "warning",
  hired: "success",
  rejected: "danger",
  withdrawn: "neutral",
};
const JOB_TONE: Record<JobStatus, Tone> = { draft: "neutral", open: "success", closed: "danger" };
const COMPANY_TONE: Record<CompanyStatus, Tone> = { pending: "warning", verified: "success", rejected: "danger" };
const CONTACT_TONE: Record<ContactStatus, Tone> = { sent: "info", accepted: "success", declined: "danger", expired: "neutral" };

export const label = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");

export function StatusBadge({ kind, status }: { kind: "app" | "job" | "company" | "contact"; status: string }) {
  const tone =
    kind === "app"
      ? APP_TONE[status as AppStatus]
      : kind === "job"
        ? JOB_TONE[status as JobStatus]
        : kind === "company"
          ? COMPANY_TONE[status as CompanyStatus]
          : CONTACT_TONE[status as ContactStatus];
  return <Badge tone={tone ?? "neutral"}>{label(status)}</Badge>;
}

export function SkillChips({ skills, tone = "neutral", empty = "None", max }: { skills: SkillRef[]; tone?: Tone; empty?: string; max?: number }) {
  if (!skills.length) return <span className="muted t-small">{empty}</span>;
  const shown = max ? skills.slice(0, max) : skills;
  return (
    <div className="chips">
      {shown.map((s) => (
        <Badge key={s.id} tone={tone}>
          {s.name}
        </Badge>
      ))}
      {max && skills.length > max && <Badge>+{skills.length - max}</Badge>}
    </div>
  );
}

// -------------------------------------------------------------------- forms
export function Field({ label: text, help, error, children, className }: { label?: string; help?: ReactNode; error?: string | null; children: ReactNode; className?: string }) {
  return (
    <div className={`field ${className ?? ""}`}>
      {text && <label>{text}</label>}
      {children}
      {error ? <div className="error-text">{error}</div> : help ? <div className="help">{help}</div> : null}
    </div>
  );
}

export function Toggle({ checked, onChange, title, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; title: string; description?: string; disabled?: boolean }) {
  return (
    <label className="toggle" style={disabled ? { opacity: 0.6, cursor: "not-allowed" } : undefined}>
      <input type="checkbox" checked={checked} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span className="track" />
      <span className="stack-8" style={{ gap: 2 }}>
        <span className="strong">{title}</span>
        {description && <span className="t-small muted">{description}</span>}
      </span>
    </label>
  );
}

export function Segmented<T extends string>({ value, options, onChange }: { value: T; options: { value: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <div className="segmented" role="tablist">
      {options.map((o) => (
        <button key={o.value} role="tab" aria-selected={o.value === value} className={o.value === value ? "on" : ""} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Tabs<T extends string>({ value, tabs, onChange }: { value: T; tabs: { value: T; label: string; count?: number }[]; onChange: (v: T) => void }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={t.value === value} className={t.value === value ? "on" : ""} onClick={() => onChange(t.value)}>
          {t.label}
          {t.count !== undefined && <Badge tone={t.value === value ? "brand" : "neutral"}>{t.count}</Badge>}
        </button>
      ))}
    </div>
  );
}

// --------------------------------------------------------------- data views
export function Card({ title, subtitle, actions, children, flush, className }: { title?: ReactNode; subtitle?: ReactNode; actions?: ReactNode; children?: ReactNode; flush?: boolean; className?: string }) {
  return (
    <section className={`card ${flush ? "flush" : ""} ${className ?? ""}`}>
      {(title || actions) && (
        <div className="card-header">
          <div className="title">
            {typeof title === "string" ? <h3>{title}</h3> : title}
            {subtitle && <div className="t-small muted" style={{ marginTop: 2 }}>{subtitle}</div>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export function StatCard({ label: text, value, help, icon, to }: { label: string; value: ReactNode; help?: ReactNode; icon?: IconName; to?: string }) {
  const body = (
    <div className="card stat">
      <div className="top">
        <span className="t-small secondary strong">{text}</span>
        {icon && (
          <span className="icon">
            <Icon name={icon} size={16} />
          </span>
        )}
      </div>
      <div className="t-stat">{value}</div>
      {help && <div className="help">{help}</div>}
    </div>
  );
  return to ? (
    <Link to={to} style={{ color: "inherit", textDecoration: "none" }}>
      {body}
    </Link>
  ) : (
    body
  );
}

export function ScoreBar({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const level = score >= 0.65 ? "high" : score >= 0.4 ? "mid" : "low";
  return (
    <div className={`score ${level}`} title={`Match score ${pct}%`}>
      <div className="bar">
        <span style={{ width: `${Math.max(2, pct)}%` }} />
      </div>
      <span className="value">{pct}%</span>
    </div>
  );
}

export function Avatar({ name, size, anon }: { name: string; size?: "lg"; anon?: boolean }) {
  const initials = anon
    ? "?"
    : name
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map((p) => p[0]?.toUpperCase())
        .join("");
  return <span className={`avatar ${size ?? ""} ${anon ? "anon" : ""}`}>{initials || "?"}</span>;
}

export function Callout({ tone = "info", children, icon }: { tone?: "info" | "success" | "warning" | "danger"; children: ReactNode; icon?: IconName }) {
  const fallback: Record<string, IconName> = { info: "info", success: "check-circle", warning: "alert", danger: "alert" };
  return (
    <div className={`callout ${tone === "info" ? "" : tone}`} role={tone === "danger" ? "alert" : "status"}>
      <Icon name={icon ?? fallback[tone]} size={16} />
      <div className="body">{children}</div>
    </div>
  );
}

export function ErrorCallout({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : String(error);
  return <Callout tone="danger">{message}</Callout>;
}

export function EmptyState({ icon = "inbox", title, children, action }: { icon?: IconName; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <div className="icon">
        <Icon name={icon} size={22} />
      </div>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action && <div style={{ marginTop: 8 }}>{action}</div>}
    </div>
  );
}

export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div className="stack-12" aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="skeleton" style={{ height: 44, opacity: 1 - i * 0.15 }} />
      ))}
    </div>
  );
}

export function PageHeader({ title, description, crumbs, actions }: { title: ReactNode; description?: ReactNode; crumbs?: { label: string; to?: string }[]; actions?: ReactNode }) {
  return (
    <header className="page-header">
      <div className="titles">
        {crumbs && (
          <div className="crumbs">
            {crumbs.map((c, i) => (
              <span key={i} className="row" style={{ gap: 6 }}>
                {i > 0 && <span>/</span>}
                {c.to ? <Link to={c.to}>{c.label}</Link> : <span>{c.label}</span>}
              </span>
            ))}
          </div>
        )}
        {typeof title === "string" ? <h1>{title}</h1> : title}
        {description && <div className="desc">{description}</div>}
      </div>
      {actions && <div className="row">{actions}</div>}
    </header>
  );
}

export function Modal({ title, description, onClose, children, footer, width }: { title: string; description?: ReactNode; onClose: () => void; children: ReactNode; footer?: ReactNode; width?: number }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} style={width ? { width } : undefined}>
        <div className="head">
          <div style={{ flex: 1 }}>
            <h2>{title}</h2>
            {description && <p className="t-small muted" style={{ marginTop: 4 }}>{description}</p>}
          </div>
          <IconButton icon="x" label="Close" variant="ghost" onClick={onClose} />
        </div>
        <div className="body">{children}</div>
        {footer && <div className="foot">{footer}</div>}
      </div>
    </div>
  );
}

export function ConfirmModal({ title, children, confirm, tone = "primary", onConfirm, onClose }: { title: string; children: ReactNode; confirm: string; tone?: "primary" | "danger"; onConfirm: () => Promise<void> | void; onClose: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  return (
    <Modal
      title={title}
      onClose={onClose}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant={tone === "danger" ? "danger" : "primary"}
            busy={busy}
            onClick={async () => {
              setBusy(true);
              setError(null);
              try {
                await onConfirm();
                onClose();
              } catch (e) {
                setError(e);
                setBusy(false);
              }
            }}
          >
            {confirm}
          </Button>
        </>
      }
    >
      <div className="stack-12">
        <div className="secondary">{children}</div>
        <ErrorCallout error={error} />
      </div>
    </Modal>
  );
}

// -------------------------------------------------------------------- hooks
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]) {
  const [state, setState] = useState<{ data: T | null; error: unknown; loading: boolean }>({ data: null, error: null, loading: true });
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let alive = true;
    setState((s) => ({ ...s, loading: true, error: null }));
    fn().then(
      (data) => alive && setState({ data, error: null, loading: false }),
      (error) => alive && setState({ data: null, error, loading: false }),
    );
    return () => {
      alive = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload, setData: (data: T) => setState({ data, error: null, loading: false }) };
}

// -------------------------------------------------------------------- toast
type ToastItem = { id: number; text: string; error?: boolean };
const ToastContext = createContext<(text: string, error?: boolean) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((text: string, error?: boolean) => {
    const id = Date.now() + Math.random();
    setItems((xs) => [...xs, { id, text, error }]);
    window.setTimeout(() => setItems((xs) => xs.filter((x) => x.id !== id)), 3800);
  }, []);
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast ${t.error ? "error" : ""}`}>
            <Icon name={t.error ? "alert" : "check-circle"} size={16} />
            {t.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);

// ------------------------------------------------------------- skill picker
let skillCache: Promise<{ id: string; name: string; category: string }[]> | null = null;
const allSkills = () => (skillCache ??= shared.skills().catch((e) => ((skillCache = null), Promise.reject(e))));

export function SkillPicker({ value, onChange, placeholder = "Add a skill", tone = "brand", exclude = [] }: { value: SkillRef[]; onChange: (v: SkillRef[]) => void; placeholder?: string; tone?: Tone; exclude?: string[] }) {
  const [skills, setSkills] = useState<{ id: string; name: string; category: string }[]>([]);
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    void allSkills().then(setSkills, () => setSkills([]));
  }, []);
  useEffect(() => {
    const close = (e: MouseEvent) => box.current && !box.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);
  const taken = useMemo(() => new Set([...value.map((v) => v.id), ...exclude]), [value, exclude]);
  const options = useMemo(() => {
    const q = text.trim().toLowerCase();
    return skills.filter((s) => !taken.has(s.id) && (!q || s.name.toLowerCase().includes(q) || s.id.includes(q))).slice(0, 8);
  }, [skills, text, taken]);
  const add = (s: { id: string; name: string }) => {
    onChange([...value, { id: s.id, name: s.name }]);
    setText("");
    setActive(0);
  };
  return (
    <div className="stack-8" ref={box} style={{ position: "relative" }}>
      {value.length > 0 && (
        <div className="chips">
          {value.map((s) => (
            <Badge key={s.id} tone={tone}>
              {s.name}
              <span className="x" role="button" aria-label={`Remove ${s.name}`} onClick={() => onChange(value.filter((v) => v.id !== s.id))}>
                <Icon name="x" size={12} />
              </span>
            </Badge>
          ))}
        </div>
      )}
      <div className="input-icon">
        <Icon name="search" size={16} />
        <input
          className="input"
          value={text}
          placeholder={placeholder}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            setText(e.target.value);
            setOpen(true);
            setActive(0);
          }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") setActive((a) => Math.min(a + 1, options.length - 1));
            else if (e.key === "ArrowUp") setActive((a) => Math.max(a - 1, 0));
            else if (e.key === "Enter" && options[active]) {
              e.preventDefault();
              add(options[active]);
            } else if (e.key === "Escape") setOpen(false);
          }}
        />
      </div>
      {open && options.length > 0 && (
        <div className="popover" style={{ left: 0, right: "auto", width: "100%", top: "100%" }}>
          <div className="list" style={{ maxHeight: 240 }}>
            {options.map((s, i) => (
              <button
                key={s.id}
                type="button"
                className="notice"
                style={{ width: "100%", textAlign: "left", border: 0, cursor: "pointer", background: i === active ? "var(--bg-subtle)" : undefined }}
                onMouseEnter={() => setActive(i)}
                onClick={() => add(s)}
              >
                <span className="strong">{s.name}</span> <span className="muted t-caption">{s.category}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------------ formats
export function fmtDate(iso: string | null | undefined, withTime = false) {
  if (!iso) return "–";
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric", ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}) });
}

export function timeAgo(iso: string) {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  if (s < 86400 * 30) return `${Math.floor(s / 86400)} d ago`;
  return fmtDate(iso);
}

export const years = (n: number) => (n === 0 ? "No experience" : `${n % 1 ? n.toFixed(1) : n} year${n === 1 ? "" : "s"}`);
export const employment = (t: string) => ({ full_time: "Full time", part_time: "Part time", contract: "Contract", internship: "Internship" })[t] ?? t;
