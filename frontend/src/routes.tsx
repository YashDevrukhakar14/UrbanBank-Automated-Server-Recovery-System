import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "@/lib/auth";
import { AppShell } from "@/components/shell/AppShell";
import { SkeletonRows } from "@/components/ui/layout";
import LoginPage from "@/pages/Login";

const Overview = lazy(() => import("@/pages/Overview"));
const Infrastructure = lazy(() => import("@/pages/Infrastructure"));
const ServerDetail = lazy(() => import("@/pages/ServerDetail"));
const Branches = lazy(() => import("@/pages/Branches"));
const BranchDetail = lazy(() => import("@/pages/BranchDetail"));
const Incidents = lazy(() => import("@/pages/Incidents"));
const IncidentDetail = lazy(() => import("@/pages/IncidentDetail"));
const Alerts = lazy(() => import("@/pages/Alerts"));
const Recovery = lazy(() => import("@/pages/Recovery"));
const FailureLab = lazy(() => import("@/pages/FailureLab"));
const Analytics = lazy(() => import("@/pages/Analytics"));
const Activity = lazy(() => import("@/pages/Activity"));
const Settings = lazy(() => import("@/pages/Settings"));
const NotFound = lazy(() => import("@/pages/NotFound"));

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center text-sm text-ink-3" aria-busy="true">
        Restoring session…
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  return <>{children}</>;
}

export function AppRoutes() {
  return (
    <Suspense fallback={<div className="p-8"><SkeletonRows /></div>}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route
          element={
            <RequireAuth>
              <AppShell />
            </RequireAuth>
          }
        >
          <Route index element={<Overview />} />
          <Route path="infrastructure" element={<Infrastructure />} />
          <Route path="infrastructure/:serverId" element={<ServerDetail />} />
          <Route path="branches" element={<Branches />} />
          <Route path="branches/:branchId" element={<BranchDetail />} />
          <Route path="incidents" element={<Incidents />} />
          <Route path="incidents/:ref" element={<IncidentDetail />} />
          <Route path="alerts" element={<Alerts />} />
          <Route path="recovery" element={<Recovery />} />
          <Route path="simulation" element={<FailureLab />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="activity" element={<Activity />} />
          <Route path="settings" element={<Settings />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
