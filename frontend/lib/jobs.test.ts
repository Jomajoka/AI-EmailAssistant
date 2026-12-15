import { describe, expect, it } from "vitest";
import type { Job } from "@/types";
import { isActive, jobResultMessage, progressLabel } from "./jobs";

const job = (overrides: Partial<Job>): Job => ({
  id: 1, kind: "sync_process", status: "succeeded", progress: {}, error: null, ...overrides,
});

describe("progressLabel", () => {
  it.each([
    [{}, "Starting…"],
    [{ stage: "syncing" as const }, "Syncing…"],
    [{ stage: "syncing" as const, fetched: 40 }, "Syncing… 40 new"],
    [{ stage: "processing" as const, processed: 10, failed: 2, total: 40 }, "Analysing 12/40"],
  ])("%j -> %s", (progress, expected) => {
    expect(progressLabel(progress)).toBe(expected);
  });
});

describe("jobResultMessage", () => {
  it("summarises a finished job", () => {
    expect(jobResultMessage(job({ progress: { fetched: 1, processed: 1, failed: 0, remaining: 0 } })))
      .toEqual(["success", "1 new email · 1 analysed"]);
  });

  it("mentions failures and leftovers", () => {
    expect(jobResultMessage(job({ progress: { fetched: 60, processed: 48, failed: 2, remaining: 10 } }))[1])
      .toBe("60 new emails · 48 analysed · 2 failed · 10 left, run again");
  });

  it("explains reauth failures", () => {
    expect(jobResultMessage(job({ status: "failed", error: "reauth_required" }))[1]).toMatch(/sign in again/);
  });
});

describe("isActive", () => {
  it("is true only for queued and running jobs", () => {
    expect(isActive(job({ status: "queued" }))).toBe(true);
    expect(isActive(job({ status: "running" }))).toBe(true);
    expect(isActive(job({ status: "failed" }))).toBe(false);
    expect(isActive(null)).toBe(false);
  });
});
