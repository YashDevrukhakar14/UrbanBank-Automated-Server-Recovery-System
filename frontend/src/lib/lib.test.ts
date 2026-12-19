import { describe, expect, it, vi } from "vitest";
import { act, renderHook } from "@testing-library/react";
import { ApiError, api, buildQuery } from "./api";
import { duration, percent, relativeTime } from "./format";
import { useDebouncedValue } from "./useDebouncedValue";
import { mockApi } from "@/test/utils";

describe("debounced value", () => {
  it("updates only after the configured delay", () => {
    vi.useFakeTimers();
    const { result, rerender } = renderHook(({ value }) => useDebouncedValue(value, 300), {
      initialProps: { value: "cpu" },
    });

    rerender({ value: "cpu-failure" });
    expect(result.current).toBe("cpu");

    act(() => vi.advanceTimersByTime(299));
    expect(result.current).toBe("cpu");
    act(() => vi.advanceTimersByTime(1));
    expect(result.current).toBe("cpu-failure");
    vi.useRealTimers();
  });
});

describe("format", () => {
  it("never renders missing availability as 100%", () => {
    expect(percent(null)).toBe("—");
    expect(percent(undefined)).toBe("—");
  });

  it("uses extra precision near 100% so 99.95% is not rounded up", () => {
    expect(percent(0.99952)).toBe("99.952%");
    expect(percent(1)).toBe("100%");
    expect(percent(0.9512)).toBe("95.12%");
  });

  it("formats durations compactly", () => {
    expect(duration(null)).toBe("—");
    expect(duration(7.4)).toBe("7s");
    expect(duration(185)).toBe("3m 5s");
    expect(duration(3 * 3600 + 120)).toBe("3h 2m");
    expect(duration(3 * 86400)).toBe("3d 0h");
  });

  it("formats relative time", () => {
    const now = Date.parse("2026-11-17T12:00:00Z");
    expect(relativeTime("2026-11-17T11:59:58Z", now)).toBe("just now");
    expect(relativeTime("2026-11-17T11:55:00Z", now)).toMatch(/5 min/);
    expect(relativeTime(null)).toBe("—");
  });
});

describe("api client", () => {
  it("builds query strings, skipping empty values and repeating arrays", () => {
    expect(buildQuery({ a: 1, b: "", c: undefined, s: ["x", "y"], t: true })).toBe("?a=1&s=x&s=y&t=true");
    expect(buildQuery({})).toBe("");
  });

  it("sends the CSRF header only on mutations", async () => {
    const { calls } = mockApi({ "GET /ping": { ok: true }, "POST /thing": { ok: true } });
    await api.get("/ping");
    await api.post("/thing", { a: 1 });
    expect(calls[0].headers["X-Requested-With"]).toBeUndefined();
    expect(calls[1].headers["X-Requested-With"]).toBe("urbanbank");
    expect(calls[1].body).toEqual({ a: 1 });
  });

  it("surfaces the backend error envelope", async () => {
    mockApi({
      "POST /incidents/1/recovery": {
        __status: 409,
        error: { code: "conflict", message: "A recovery is already queued", request_id: "abc" },
      },
    });
    const err = await api.post("/incidents/1/recovery", {}).catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 409, code: "conflict", message: "A recovery is already queued", requestId: "abc" });
  });
});
