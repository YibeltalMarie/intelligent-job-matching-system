import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { homeFor, useAuth } from "../../auth/AuthContext";
import { Button, Callout, ErrorCallout, Field } from "../../components/ui";
import AuthLayout from "./AuthLayout";

const DEMO = [
  { label: "Job seeker", email: "seeker@demo.local", password: "demo12345" },
  { label: "Company", email: "company@demo.local", password: "demo12345" },
  { label: "Admin", email: "admin@jobmatch.local", password: "admin12345" },
];

export default function SignIn() {
  const { user, ready, signIn } = useAuth();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  // while a submit is running, the submit handler decides where to go
  if (ready && user && !busy) return <Navigate to={homeFor(user.role)} replace />;

  const submit = async (e?: FormEvent, creds?: { email: string; password: string }) => {
    e?.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const account = await signIn(creds?.email ?? email, creds?.password ?? password);
      const next = params.get("next");
      navigate(next && next.startsWith(homeFor(account.role)) ? next : homeFor(account.role), { replace: true });
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  };

  return (
    <AuthLayout>
      <form className="auth-form" onSubmit={submit}>
        <div className="stack-8">
          <h1>Sign in</h1>
          <p className="secondary">Welcome back. Use the account you registered with.</p>
        </div>
        {params.get("reason") === "expired" && <Callout tone="warning">Your session ended. Please sign in again.</Callout>}
        <ErrorCallout error={error} />
        <Field label="Email">
          <input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password">
          <input className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button variant="primary" type="submit" busy={busy} block>
          Sign in
        </Button>
        <p className="t-small secondary" style={{ textAlign: "center" }}>
          New here? <Link to="/register">Create an account</Link>
        </p>
        <div className="demo-logins">
          Demo accounts (after running the seed script):{" "}
          {DEMO.map((d, i) => (
            <span key={d.email}>
              {i > 0 && " · "}
              <button type="button" onClick={() => void submit(undefined, d)}>
                {d.label}
              </button>
            </span>
          ))}
        </div>
      </form>
    </AuthLayout>
  );
}
