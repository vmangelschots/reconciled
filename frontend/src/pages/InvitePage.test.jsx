import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import * as auth from "../api/auth";
import * as api from "../api/household";
import { ToastProvider } from "../components/ui/Toast";
import { InvitePage } from "./InvitePage";

vi.mock("../api/household");
vi.mock("../api/auth", async (importOriginal) => ({ ...(await importOriginal()), getAuthConfig: vi.fn() }));

function renderPage(entry = "/invite/tok") {
  return render(
    <ToastProvider>
      <MemoryRouter initialEntries={[entry]}>
        <Routes>
          <Route path="/invite/:token" element={<InvitePage />} />
        </Routes>
      </MemoryRouter>
    </ToastProvider>,
  );
}

const INVITE = { household: "The Peeters household", signed_in_as: null, already_member: false };

beforeEach(() => {
  vi.clearAllMocks();
  auth.getAuthConfig.mockResolvedValue({ sso: null });
  vi.stubGlobal("location", { ...window.location, assign: vi.fn() });
});

describe("InvitePage", () => {
  it("names the household and warns what members see", async () => {
    api.getInvite.mockResolvedValue(INVITE);
    renderPage();
    expect(await screen.findByText(/join The Peeters household/)).toBeInTheDocument();
    expect(screen.getByText("Members see all of the household's data.")).toBeInTheDocument();
  });

  it("makes a new login", async () => {
    api.getInvite.mockResolvedValue(INVITE);
    api.acceptInvite.mockResolvedValue({});
    renderPage();
    await userEvent.type(await screen.findByLabelText("Username"), "newbie");
    await userEvent.type(screen.getByLabelText("Password"), "a long password");
    await userEvent.click(screen.getByRole("button", { name: "Join" }));
    await waitFor(() => expect(window.location.assign).toHaveBeenCalledWith("/"));
    expect(api.acceptInvite).toHaveBeenCalledWith("tok", {
      username: "newbie",
      password: "a long password",
      existing: false,
    });
  });

  it("signs in with an existing login", async () => {
    api.getInvite.mockResolvedValue(INVITE);
    api.acceptInvite.mockResolvedValue({});
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "I have a login" }));
    await userEvent.type(screen.getByLabelText("Username"), "ann");
    await userEvent.type(screen.getByLabelText("Password"), "pw");
    await userEvent.click(screen.getByRole("button", { name: "Join" }));
    await waitFor(() => expect(api.acceptInvite).toHaveBeenCalled());
    expect(api.acceptInvite.mock.calls[0][1].existing).toBe(true);
  });

  it("just asks a signed-in user to confirm", async () => {
    api.getInvite.mockResolvedValue({ ...INVITE, signed_in_as: "ann" });
    api.acceptInvite.mockResolvedValue({});
    renderPage();
    await userEvent.click(await screen.findByRole("button", { name: "Join as ann" }));
    await waitFor(() => expect(api.acceptInvite).toHaveBeenCalledWith("tok", {}));
  });

  it("says when they're already a member", async () => {
    api.getInvite.mockResolvedValue({ ...INVITE, signed_in_as: "ann", already_member: true });
    renderPage();
    expect(await screen.findByText(/already a member/)).toBeInTheDocument();
  });

  it("says a bad link no longer works, and nothing else", async () => {
    api.getInvite.mockRejectedValue(new Error("nope"));
    renderPage();
    expect(await screen.findByText("This invite link no longer works. Ask for a new one.")).toBeInTheDocument();
  });

  it("shows why a login couldn't be made and keeps the form", async () => {
    api.getInvite.mockResolvedValue(INVITE);
    api.acceptInvite.mockRejectedValue({ data: { detail: "That username is already taken." } });
    renderPage();
    await userEvent.type(await screen.findByLabelText("Username"), "ann");
    await userEvent.type(screen.getByLabelText("Password"), "a long password");
    await userEvent.click(screen.getByRole("button", { name: "Join" }));
    expect(await screen.findByText("That username is already taken.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Join" })).toBeEnabled();
  });

  it("offers only a username and password without a provider", async () => {
    api.getInvite.mockResolvedValue(INVITE);
    renderPage();
    await screen.findByLabelText("Username");
    await waitFor(() => expect(auth.getAuthConfig).toHaveBeenCalled());
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("offers joining through the provider", async () => {
    auth.getAuthConfig.mockResolvedValue({ sso: { name: "Authentik" } });
    api.getInvite.mockResolvedValue(INVITE);
    renderPage();
    const link = await screen.findByRole("link", { name: "Join with Authentik" });
    expect(link).toHaveAttribute("href", "http://localhost:8000/api/auth/sso/start/?next=%2F&invite=tok");
    expect(screen.getByLabelText("Username")).toBeInTheDocument();
  });

  it("doesn't offer the provider to a signed-in user", async () => {
    auth.getAuthConfig.mockResolvedValue({ sso: { name: "Authentik" } });
    api.getInvite.mockResolvedValue({ ...INVITE, signed_in_as: "An Peeters" });
    renderPage();
    await screen.findByRole("button", { name: "Join as An Peeters" });
    await waitFor(() => expect(auth.getAuthConfig).toHaveBeenCalled());
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("says the link stopped working after the provider sent them back", async () => {
    api.getInvite.mockRejectedValue(new Error("gone"));
    renderPage("/invite/tok?sso_error=invite-gone");
    expect(await screen.findByText("This invite link no longer works. Ask for a new one.")).toBeInTheDocument();
  });
});
