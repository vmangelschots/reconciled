import { useEffect, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { getAuthConfig, ssoErrorMessage, ssoStartUrl } from "../api/auth";
import { useAuth } from "../auth/AuthContext";
import { useToast } from "../components/ui/Toast";
import { Button, buttonVariants } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { Label } from "../components/ui/Label";
import { OrDivider } from "../components/ui/OrDivider";
import { cn } from "../lib/cn";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const toast = useToast();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  // The provider, when this instance has one. See specs/single-sign-on.
  const [sso, setSso] = useState(null);

  useEffect(() => {
    getAuthConfig()
      .then((config) => setSso(config.sso))
      .catch(() => setSso(null));
  }, []);

  const from = location.state?.from;
  const next = from ? `${from.pathname}${from.search ?? ""}` : "/";
  const ssoError = ssoErrorMessage(searchParams.get("sso_error"), sso?.name);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      await login(username, password);
      navigate(from?.pathname ?? "/", { replace: true });
    } catch (e) {
      // A login with no household is told why; a wrong password isn't told more.
      toast.error(e.status === 403 ? e.data?.detail : "Invalid username or password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-8 shadow-sm">
        <h1 className="mb-6 text-xl font-semibold text-ink-primary">reconciled</h1>
        {ssoError && (
          <p role="alert" className="mb-4 rounded-lg bg-surface-2 px-3 py-2 text-sm text-ink-primary">
            {ssoError}
          </p>
        )}
        {sso && (
          <div className="mb-4 flex flex-col gap-4">
            <a href={ssoStartUrl({ next })} className={cn(buttonVariants(), "w-full")}>
              Sign in with {sso.name}
            </a>
            <OrDivider />
          </div>
        )}
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="username">Username</Label>
            <Input
              id="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </div>
          <Button type="submit" variant={sso ? "outline" : "default"} disabled={submitting} className="mt-2">
            {submitting ? "Signing in..." : "Sign in"}
          </Button>
        </form>
        <p className="mt-6 text-sm text-ink-secondary">
          New here? Ask someone in your household, or whoever runs Reconciled, for an invite link.
        </p>
      </div>
    </main>
  );
}
