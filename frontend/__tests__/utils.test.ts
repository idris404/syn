import { describe, expect, it } from "vitest";

import { cn, statusClass } from "@/lib/utils";

describe("cn", () => {
  it("joins conditional classes and resolves Tailwind conflicts", () => {
    expect(cn("px-2", false && "hidden", "px-4", { "font-bold": true })).toBe(
      "px-4 font-bold",
    );
  });
});

describe("statusClass", () => {
  it.each([
    ["RECRUITING", "status-recruiting"],
    ["COMPLETED", "status-completed"],
    ["ACTIVE_NOT_RECRUITING", "status-active-not-recruiting"],
    ["recruiting", "status-recruiting"],
    ["UNKNOWN", "status-default"],
    [null, "status-default"],
    [undefined, "status-default"],
  ])("maps %s to %s", (status, expected) => {
    expect(statusClass(status)).toBe(expected);
  });
});
