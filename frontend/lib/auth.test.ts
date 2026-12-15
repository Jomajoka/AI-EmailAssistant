import { describe, expect, it } from "vitest";
import { loginRedirectFor } from "./api";
import { loginMessage } from "./loginMessages";

describe("loginRedirectFor", () => {
  it.each([
    ['{"detail":"reauth_required"}', "/login?error=reauth_required"],
    ['{"detail":"Session expired"}', "/login?expired=1"],
    ['{"detail":"User not found"}', "/login?expired=1"],
    ['{"detail":"Not authenticated"}', "/login"],
    ["not json", "/login"],
  ])("%s -> %s", (body, expected) => {
    expect(loginRedirectFor(body)).toBe(expected);
  });
});

describe("loginMessage", () => {
  it("explains known errors", () => {
    expect(loginMessage(new URLSearchParams("error=missing_scope"))).toMatch(/permission to read your Gmail/);
  });

  it("falls back for unknown errors", () => {
    expect(loginMessage(new URLSearchParams("error=weird"))).toBe("Sign-in failed. Please try again.");
  });

  it("shows the expired-session message", () => {
    expect(loginMessage(new URLSearchParams("expired=1"))).toMatch(/session has expired/);
  });

  it("is empty for a normal visit", () => {
    expect(loginMessage(new URLSearchParams(""))).toBeNull();
  });
});
