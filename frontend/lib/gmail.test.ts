import { describe, expect, it } from "vitest";
import { gmailThreadUrl } from "./gmail";

describe("gmailThreadUrl", () => {
  it("selects the account with authuser", () => {
    expect(gmailThreadUrl("me+work@example.com", "18c2f")).toBe(
      "https://mail.google.com/mail/?authuser=me%2Bwork%40example.com#all/18c2f",
    );
  });

  it("works without a known account", () => {
    expect(gmailThreadUrl(undefined, "18c2f")).toBe("https://mail.google.com/mail/#all/18c2f");
  });

  it("is null without a thread", () => {
    expect(gmailThreadUrl("me@example.com", null)).toBeNull();
  });
});
