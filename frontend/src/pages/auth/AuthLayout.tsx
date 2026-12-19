import type { ReactNode } from "react";
import { Icon } from "../../components/icons";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth">
      <aside className="auth-aside">
        <div className="row" style={{ gap: 10 }}>
          <span className="logo">
            <Icon name="check" size={18} strokeWidth={3} />
          </span>
          <span style={{ fontWeight: 700, fontSize: 16 }}>JobMatch</span>
        </div>
        <div className="stack-24">
          <p className="quote">Find the jobs that fit your skills, and the people who fit your jobs, with every score explained.</p>
          <div className="points">
            <div>
              <Icon name="sparkles" size={18} />
              <span>Job seekers upload a CV once and see their top matches, with the missing skills and a learning path.</span>
            </div>
            <div>
              <Icon name="users" size={18} />
              <span>Companies post jobs and get their applicants ranked, plus suggested candidates who chose to be found.</span>
            </div>
            <div>
              <Icon name="lock" size={18} />
              <span>Each role sees only its own data. Job seekers never see each other.</span>
            </div>
          </div>
        </div>
        <div className="t-caption" style={{ color: "#94a3b8" }}>
          SWEG5012 Advanced Algorithms and Problem Solving · AASTU
        </div>
      </aside>
      <div className="auth-main">{children}</div>
    </div>
  );
}
