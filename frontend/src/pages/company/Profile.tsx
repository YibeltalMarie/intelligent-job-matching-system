import { useEffect, useState } from "react";
import { company, type CompanyProfile } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { Button, Card, ErrorCallout, Field, Loading, PageHeader, StatusBadge, useAsync, useToast } from "../../components/ui";
import { PasswordCard } from "../seeker/Profile";

export default function Profile() {
  const { data, error, loading } = useAsync(company.profile, []);
  const { refresh } = useAuth();
  const [form, setForm] = useState<Partial<CompanyProfile>>({});
  const [saving, setSaving] = useState(false);
  const toast = useToast();
  useEffect(() => {
    if (data) setForm(data);
  }, [data]);
  if (loading) return <Loading />;
  if (error) return <ErrorCallout error={error} />;
  const set = (key: keyof CompanyProfile) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  return (
    <>
      <PageHeader title="Company profile" description="Shown to job seekers on your job posts and contact requests." actions={data && <StatusBadge kind="company" status={data.status} />} />
      <div className="stack" style={{ maxWidth: 760 }}>
        <Card title="Details">
          <form
            className="stack"
            onSubmit={async (e) => {
              e.preventDefault();
              setSaving(true);
              try {
                setForm(await company.updateProfile({ name: form.name, website: form.website || null, location: form.location || null, about: form.about || null }));
                toast("Profile saved");
                void refresh();
              } catch (err) {
                toast((err as Error).message, true);
              } finally {
                setSaving(false);
              }
            }}
          >
            <div className="form-grid">
              <Field label="Company name">
                <input className="input" required value={form.name ?? ""} onChange={set("name")} />
              </Field>
              <Field label="Website">
                <input className="input" value={form.website ?? ""} onChange={set("website")} placeholder="https://" />
              </Field>
              <Field label="Location">
                <input className="input" value={form.location ?? ""} onChange={set("location")} />
              </Field>
              <Field label="About" className="full">
                <textarea className="textarea" rows={5} value={form.about ?? ""} onChange={set("about")} placeholder="What your company does" />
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
      </div>
    </>
  );
}
