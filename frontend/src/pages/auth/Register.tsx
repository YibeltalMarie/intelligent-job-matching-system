import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { auth } from "../../api";
import { homeFor, useAuth } from "../../auth/AuthContext";
import { Icon } from "../../components/icons";
import { Button, ErrorCallout, Field } from "../../components/ui";
import AuthLayout from "./AuthLayout";

export default function Register() {
  const { user, ready, startSession } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [role, setRole] = useState<"seeker" | "company">(params.get("role") === "company" ? "company" : "seeker");
  const [form, setForm] = useState({ name: "", email: "", password: "", location: "", website: "" });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  // while a submit is running, the submit handler decides where to go
  if (ready && user && !busy) return <Navigate to={homeFor(user.role)} replace />;
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const session =
        role === "seeker"
          ? await auth.registerSeeker({ name: form.name, email: form.email, password: form.password, location: form.location || undefined })
          : await auth.registerCompany({ company_name: form.name, email: form.email, password: form.password, website: form.website || undefined, location: form.location || undefined });
      startSession(session);
      navigate(role === "seeker" ? "/seeker/cv?welcome=1" : "/company", { replace: true });
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  };

  return (
    <AuthLayout>
      <form className="auth-form" onSubmit={submit}>
        <div className="stack-8">
          <h1>Create an account</h1>
          <p className="secondary">Choose how you will use JobMatch.</p>
        </div>
        <div className="role-pick">
          <button type="button" className={role === "seeker" ? "on" : ""} onClick={() => setRole("seeker")}>
            <Icon name="user" size={20} />
            <span className="strong">I am looking for work</span>
            <span className="t-caption muted">Upload a CV and see matched jobs</span>
          </button>
          <button type="button" className={role === "company" ? "on" : ""} onClick={() => setRole("company")}>
            <Icon name="building" size={20} />
            <span className="strong">I am hiring</span>
            <span className="t-caption muted">Post jobs and rank applicants</span>
          </button>
        </div>
        <ErrorCallout error={error} />
        <Field label={role === "seeker" ? "Full name" : "Company name"}>
          <input className="input" required value={form.name} onChange={set("name")} autoComplete={role === "seeker" ? "name" : "organization"} />
        </Field>
        <Field label="Email">
          <input className="input" type="email" required value={form.email} onChange={set("email")} autoComplete="email" />
        </Field>
        <Field label="Password" help="At least 8 characters.">
          <input className="input" type="password" required minLength={8} value={form.password} onChange={set("password")} autoComplete="new-password" />
        </Field>
        <div className="form-grid">
          <Field label="Location (optional)">
            <input className="input" value={form.location} onChange={set("location")} placeholder="Addis Ababa" />
          </Field>
          {role === "company" && (
            <Field label="Website (optional)">
              <input className="input" value={form.website} onChange={set("website")} placeholder="https://" />
            </Field>
          )}
        </div>
        {role === "company" && <p className="t-small muted">An administrator verifies new companies before their jobs go public. You can prepare drafts meanwhile.</p>}
        <Button variant="primary" type="submit" busy={busy} block>
          Create account
        </Button>
        <p className="t-small secondary" style={{ textAlign: "center" }}>
          Already registered? <Link to="/signin">Sign in</Link>
        </p>
      </form>
    </AuthLayout>
  );
}
