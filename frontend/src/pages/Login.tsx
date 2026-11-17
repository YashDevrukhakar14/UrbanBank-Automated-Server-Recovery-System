import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/form";

const DEMO_ACCOUNTS = [
  ["admin@urbanbank.demo", "Administrator"],
  ["engineer@urbanbank.demo", "Infrastructure Engineer"],
  ["responder@urbanbank.demo", "Incident Responder"],
  ["observer@urbanbank.demo", "Read-only Observer"],
] as const;

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-[1.1fr_1fr]">
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-line bg-surface p-12 lg:flex">
        <div className="flex items-center gap-2.5">
          <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden>
            <rect width="32" height="32" rx="7" className="fill-accent" />
            <path d="M9 8v9.5a7 7 0 0 0 14 0V8" fill="none" className="stroke-accent-fg" strokeWidth="3" strokeLinecap="round" />
            <circle cx="23" cy="8" r="2.4" className="fill-ok" />
          </svg>
          <span className="text-sm font-semibold">UrbanBank</span>
        </div>
        <div className="max-w-md space-y-6">
          <h1 className="text-3xl font-semibold leading-tight tracking-tight">
            Branch infrastructure reliability, from first signal to verified recovery.
          </h1>
          <ol className="grid grid-cols-7 gap-1 font-mono text-[10px] uppercase tracking-wider text-ink-3">
            {["Observe", "Detect", "Investigate", "Respond", "Recover", "Verify", "Learn"].map((s, i) => (
              <li key={s} className="space-y-1.5">
                <div className={i < 6 ? "h-0.5 bg-accent" : "h-0.5 bg-ok"} />
                <div>{s}</div>
              </li>
            ))}
          </ol>
        </div>
        <p className="max-w-md text-xs text-ink-3">
          Demonstration environment. Branch servers are simulated agents; no real banking systems or customer data are
          connected. Not certified for production banking use.
        </p>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-sm space-y-6" aria-label="Sign in">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold">Sign in to the console</h2>
            <p className="text-sm text-ink-2">Use your operator account.</p>
          </div>
          <div className="space-y-4">
            <Field label="Email" htmlFor="email">
              <Input id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </Field>
            <Field label="Password" htmlFor="password">
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </Field>
          </div>
          {error && (
            <p role="alert" className="rounded border border-crit/30 bg-crit/10 px-3 py-2 text-sm text-crit">
              {error}
            </p>
          )}
          <Button type="submit" variant="primary" className="w-full justify-center" loading={busy}>
            Sign in
          </Button>
          <div className="space-y-2 rounded-md border border-dashed border-line-strong p-3">
            <div className="flex items-center gap-1.5 text-xs font-medium text-ink-2">
              <ShieldCheck className="h-3.5 w-3.5" /> Demo accounts
            </div>
            <ul className="space-y-1">
              {DEMO_ACCOUNTS.map(([addr, role]) => (
                <li key={addr}>
                  <button type="button" className="flex w-full justify-between text-left text-xs hover:text-accent" onClick={() => setEmail(addr)}>
                    <span className="font-mono">{addr}</span>
                    <span className="text-ink-3">{role}</span>
                  </button>
                </li>
              ))}
            </ul>
            <p className="text-2xs text-ink-3">The password is DEMO_USER_PASSWORD from your .env file.</p>
          </div>
        </form>
      </section>
    </div>
  );
}
