import { apiFetch, apiUrl } from "./client";

// Sign-in options and single sign-on. See specs/single-sign-on.

/** `{ sso: null }`, or `{ sso: { name } }` when a provider is configured. */
export function getAuthConfig() {
  return apiFetch("/api/auth/config/");
}

/** Where the provider's button goes: a browser navigation through the
 * provider and back, not an API call. `next` is the page to land on;
 * `invite` joins that invite's household on the way. */
export function ssoStartUrl({ next = "/", invite } = {}) {
  const params = new URLSearchParams({ next });
  if (invite) params.set("invite", invite);
  return apiUrl(`/api/auth/sso/start/?${params}`);
}

const NO_HOUSEHOLD = "This login isn't part of a household yet. Ask the person who runs Reconciled to add you.";

/** What the sign-in page says after the provider sent someone back
 * without signing them in, or null for an error it doesn't know. */
export function ssoErrorMessage(code, providerName = "Authentik") {
  switch (code) {
    case "no-household":
      return NO_HOUSEHOLD;
    case "unverified":
    case "ambiguous":
      return `Couldn't sign you in with ${providerName}. Ask the person who runs Reconciled.`;
    case "failed":
      return `Signing in with ${providerName} didn't work. Try again.`;
    default:
      return null;
  }
}
