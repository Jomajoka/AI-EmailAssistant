import { describe, expect, it } from "vitest";
import type { Email } from "@/types";
import { matchesSearch } from "./emailSearch";

const email: Email = {
  id: 1, thread_id: null, received_at: "2026-12-15T09:00:00Z",
  sender: "Ana Lopez <ana@example.com>", subject: "Budget review", summary: "Ana wants to move the meeting to Friday",
};

describe("matchesSearch", () => {
  it.each([
    ["", true],
    ["budget", true],
    ["ANA friday", true],
    ["example.com", true],
    ["budget monday", false],
  ])("%j -> %s", (query, expected) => {
    expect(matchesSearch(email, query)).toBe(expected);
  });

  it("handles missing fields", () => {
    expect(matchesSearch({ ...email, sender: null, subject: null, summary: undefined }, "x")).toBe(false);
  });
});
