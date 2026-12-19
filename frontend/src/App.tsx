import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { Role } from "./api";
import { homeFor, useAuth } from "./auth/AuthContext";
import Shell from "./components/Shell";
import { EmptyState, ButtonLink } from "./components/ui";
import AdminMap from "./pages/admin/AlgorithmMap";
import AdminAudit from "./pages/admin/Audit";
import AdminBenchmarks from "./pages/admin/Benchmarks";
import AdminCompanies from "./pages/admin/Companies";
import AdminDuplicates from "./pages/admin/Duplicates";
import AdminJobs from "./pages/admin/Jobs";
import AdminLab from "./pages/admin/Lab";
import AdminOverview from "./pages/admin/Overview";
import AdminScenarios from "./pages/admin/Scenarios";
import AdminSeeker from "./pages/admin/SeekerDetail";
import AdminTaxonomy from "./pages/admin/Taxonomy";
import AdminUsers from "./pages/admin/Users";
import AdminWalkthrough from "./pages/admin/Walkthrough";
import Register from "./pages/auth/Register";
import SignIn from "./pages/auth/SignIn";
import CompanyApplication from "./pages/company/ApplicationDetail";
import CompanyCandidate from "./pages/company/CandidateProfile";
import CompanyJobDetail from "./pages/company/JobDetail";
import CompanyJobEditor from "./pages/company/JobEditor";
import CompanyJobs from "./pages/company/Jobs";
import CompanyOverview from "./pages/company/Overview";
import CompanyProfilePage from "./pages/company/Profile";
import CompanyRequests from "./pages/company/Requests";
import SeekerApplications from "./pages/seeker/Applications";
import SeekerCv from "./pages/seeker/CvSkills";
import SeekerJob from "./pages/seeker/JobDetail";
import SeekerMatches from "./pages/seeker/Matches";
import SeekerProfilePage from "./pages/seeker/Profile";
import SeekerRequests from "./pages/seeker/Requests";

/** Lets a signed in user with the right role through; sends everyone else away. */
function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <div className="center-pad" style={{ minHeight: "100vh" }}><span className="spinner" /></div>;
  if (!user) return <Navigate to={`/signin?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

function Home() {
  const { user, ready } = useAuth();
  if (!ready) return null;
  return <Navigate to={user ? homeFor(user.role) : "/signin"} replace />;
}

function NotFound() {
  return (
    <div className="center-pad" style={{ minHeight: "100vh" }}>
      <EmptyState icon="search" title="Page not found" action={<ButtonLink to="/" variant="primary">Go home</ButtonLink>}>
        The page you opened does not exist or you do not have access to it.
      </EmptyState>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/signin" element={<SignIn />} />
      <Route path="/register" element={<Register />} />

      <Route path="/seeker" element={<RequireRole role="seeker"><Shell /></RequireRole>}>
        <Route index element={<SeekerMatches />} />
        <Route path="jobs/:id" element={<SeekerJob />} />
        <Route path="applications" element={<SeekerApplications />} />
        <Route path="requests" element={<SeekerRequests />} />
        <Route path="cv" element={<SeekerCv />} />
        <Route path="profile" element={<SeekerProfilePage />} />
      </Route>

      <Route path="/company" element={<RequireRole role="company"><Shell /></RequireRole>}>
        <Route index element={<CompanyOverview />} />
        <Route path="jobs" element={<CompanyJobs />} />
        <Route path="jobs/new" element={<CompanyJobEditor />} />
        <Route path="jobs/:id" element={<CompanyJobDetail />} />
        <Route path="jobs/:id/edit" element={<CompanyJobEditor />} />
        <Route path="applications/:id" element={<CompanyApplication />} />
        <Route path="candidates/:id" element={<CompanyCandidate />} />
        <Route path="requests" element={<CompanyRequests />} />
        <Route path="profile" element={<CompanyProfilePage />} />
      </Route>

      <Route path="/admin" element={<RequireRole role="admin"><Shell /></RequireRole>}>
        <Route index element={<AdminOverview />} />
        <Route path="companies" element={<AdminCompanies />} />
        <Route path="users" element={<AdminUsers />} />
        <Route path="seekers/:id" element={<AdminSeeker />} />
        <Route path="jobs" element={<AdminJobs />} />
        <Route path="duplicates" element={<AdminDuplicates />} />
        <Route path="taxonomy" element={<AdminTaxonomy />} />
        <Route path="audit" element={<AdminAudit />} />
        <Route path="map" element={<AdminMap />} />
        <Route path="walkthrough" element={<AdminWalkthrough />} />
        <Route path="lab" element={<AdminLab />} />
        <Route path="scenarios" element={<AdminScenarios />} />
        <Route path="benchmarks" element={<AdminBenchmarks />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
