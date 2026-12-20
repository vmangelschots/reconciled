import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as auth from "../api/auth";
import { ToastProvider } from "../components/ui/Toast";
import { LoginPage } from "./LoginPage";

vi.mock("../auth/AuthContext", () => ({ useAuth: () => ({ login: vi.fn() }) }));
vi.mock("../api/auth", async (importOriginal) => ({ ...(await importOriginal()), getAuthConfig: vi.fn() }));

function renderPage(entry = "/login") {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={[entry]}>
        <LoginPage />
      </MemoryRouter>
    </ToastProvider>,
  );
}

const SSO_OFF = { sso: null };
const SSO_ON = { sso: { name: "Authentik" } };

beforeEach(() => {
  vi.clearAllMocks();
  auth.getAuthConfig.mockResolvedValue(SSO_OFF);
});

describe("LoginPage", () => {
  it("says how to get a login, and offers no way to create one", async () => {
    renderPage();
    expect(
      screen.getByText("New here? Ask someone in your household, or whoever runs Reconciled, for an invite link."),
    ).toBeInTheDocument();
    await vi.waitFor(() => expect(auth.getAuthConfig).toHaveBeenCalled());
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Sign in"]);
  });

  it("offers the provider when one is configured", async () => {
    auth.getAuthConfig.mockResolvedValue(SSO_ON);
    renderPage();
    const link = await screen.findByRole("link", { name: "Sign in with Authentik" });
    expect(link).toHaveAttribute("href", "http://localhost:8000/api/auth/sso/start/?next=%2F");
    expect(screen.getByRole("button", { name: "Sign in" })).toBeInTheDocument();
  });

  it("keeps the page that was asked for", async () => {
    auth.getAuthConfig.mockResolvedValue(SSO_ON);
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={[{ pathname: "/login", state: { from: { pathname: "/budgets", search: "?m=1" } } }]}>
          <LoginPage />
        </MemoryRouter>
      </ToastProvider>,
    );
    const link = await screen.findByRole("link", { name: "Sign in with Authentik" });
    expect(link.getAttribute("href")).toContain("next=%2Fbudgets%3Fm%3D1");
  });

  it.each([
    ["no-household", "This login isn't part of a household yet. Ask the person who runs Reconciled to add you."],
    ["unverified", "Couldn't sign you in with Authentik. Ask the person who runs Reconciled."],
    ["ambiguous", "Couldn't sign you in with Authentik. Ask the person who runs Reconciled."],
    ["failed", "Signing in with Authentik didn't work. Try again."],
  ])("explains %s after the provider", async (code, message) => {
    auth.getAuthConfig.mockResolvedValue(SSO_ON);
    renderPage(`/login?sso_error=${code}`);
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
  });

  it("says nothing for an error it doesn't know", async () => {
    renderPage("/login?sso_error=whatever");
    await vi.waitFor(() => expect(auth.getAuthConfig).toHaveBeenCalled());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
