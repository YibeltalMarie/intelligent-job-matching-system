import { useEffect, useState, type FormEvent } from "react";
import { auth, seeker, type SeekerProfile } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Button, Card, ConfirmModal, ErrorCallout, Field, Loading, PageHeader, Toggle, useAsync, useToast } from "../../components/ui";

export default function Profile() {
  const { data, error, loading } = useAsync(seeker.profile, []);
  const { refresh, signOut } = useAuth();
  const [form, setForm] = useState<Partial<SeekerProfile>>({});
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const toast = useToast();
  useEffect(() => {
    if (data) setForm(data);
  }, [data]);

  const save = async (changes: Partial<SeekerProfile>, message = "Profile saved") => {
    setSaving(true);
    try {
      const updated = await seeker.updateProfile(changes);
      setForm(updated);
      toast(message);
      void refresh();
    } catch (e) {
      toast((e as Error).message, true);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Loading />;
  if (error) return <ErrorCallout error={error} />;
  const set = (key: keyof SeekerProfile) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [key]: e.target.value });

  return (
    <>
      <PageHeader title="Settings" description="Your profile details, visibility to companies and account." />
      <div className="stack" style={{ maxWidth: 760 }}>
        <Card title="Visibility">
          <div className="stack">
            <Toggle
              checked={!!form.open_to_offers}
              disabled={saving}
              onChange={(v) => void save({ open_to_offers: v }, v ? "You are now visible in suggested candidates" : "You are hidden from suggested candidates")}
              title="Open to offers"
              description="Companies can find you in Suggested candidates. Before you accept a request they see only an anonymous ID, your skills, years of experience, region and match score."
            />
            <Toggle checked={!!form.remote_ok} disabled={saving} onChange={(v) => void save({ remote_ok: v })} title="Open to remote work" />
          </div>
        </Card>
        <Card title="Profile">
          <form
            className="stack"
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              void save({ name: form.name, headline: form.headline, location: form.location, phone: form.phone, years_experience: Number(form.years_experience) });
            }}
          >
            <div className="form-grid">
              <Field label="Full name">
                <input className="input" required value={form.name ?? ""} onChange={set("name")} />
              </Field>
              <Field label="Headline">
                <input className="input" value={form.headline ?? ""} onChange={set("headline")} placeholder="Backend Developer" />
              </Field>
              <Field label="Location">
                <input className="input" value={form.location ?? ""} onChange={set("location")} />
              </Field>
              <Field label="Phone">
                <input className="input" value={form.phone ?? ""} onChange={set("phone")} />
              </Field>
              <Field label="Years of experience" help="Read from your CV. Correct it here if needed.">
                <input className="input" type="number" min={0} max={50} step={0.5} value={form.years_experience ?? 0} onChange={set("years_experience")} />
              </Field>
              <Field label="Email">
                <input className="input" value={form.email ?? ""} disabled />
              </Field>
            </div>
            <div>
              <Button variant="primary" type="submit" busy={saving}>
                Save profile
              </Button>
            </div>
          </form>
        </Card>
        <PasswordCard />
        <Card title="Delete account">
          <div className="row-between">
            <p className="t-small secondary">Removes your profile and CV. Companies keep your past applications without your name, contact details or CV.</p>
            <Button variant="danger" icon="trash" onClick={() => setDeleting(true)}>
              Delete account
            </Button>
          </div>
        </Card>
      </div>
      {deleting && (
        <ConfirmModal
          title="Delete your account?"
          confirm="Delete permanently"
          tone="danger"
          onClose={() => setDeleting(false)}
          onConfirm={async () => {
            await seeker.deleteAccount();
            signOut();
          }}
        >
          This cannot be undone. Your profile, CV and CV history are deleted, and your applications become anonymous.
        </ConfirmModal>
      )}
    </>
  );
}

export function PasswordCard() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  return (
    <Card title="Password">
      <form
        className="stack"
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            await auth.changePassword(current, next);
            setCurrent("");
            setNext("");
            toast("Password changed");
          } catch (err) {
            setError(err);
          } finally {
            setBusy(false);
          }
        }}
      >
        <ErrorCallout error={error} />
        <div className="form-grid">
          <Field label="Current password">
            <input className="input" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
          </Field>
          <Field label="New password" help="At least 8 characters.">
            <input className="input" type="password" autoComplete="new-password" required minLength={8} value={next} onChange={(e) => setNext(e.target.value)} />
          </Field>
        </div>
        <div>
          <Button type="submit" busy={busy}>
            Change password
          </Button>
        </div>
      </form>
    </Card>
  );
}
