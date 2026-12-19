import { describe, expect, it } from "vitest";

import { periodProblem, type Period } from "./period";

const NOW = new Date("2026-12-20T10:00:00");
const range = (from: string, to: string): Period => ({ mode: "range", month: "", year: "", from, to });

describe("periodProblem (v0.23)", () => {
  it("năm gõ dở / ngoài khoảng 2000 đến nay -> lỗi, không lọc", () => {
    expect(periodProblem(range("0026-02-19", "2026-12-17"), NOW)).toMatch(/Ngày không hợp lệ/);
    expect(periodProblem(range("1999-12-31", ""), NOW)).toMatch(/Ngày không hợp lệ/);
    expect(periodProblem(range("", "2027-01-01"), NOW)).toMatch(/Ngày không hợp lệ/);
    expect(periodProblem({ mode: "month", month: "0026-02", year: "", from: "", to: "" }, NOW)).toMatch(
      /Ngày không hợp lệ/,
    );
  });

  it("ngày bắt đầu sau ngày kết thúc -> lỗi; hợp lệ -> null", () => {
    expect(periodProblem(range("2026-12-17", "2026-02-19"), NOW)).toBe("Ngày bắt đầu phải trước ngày kết thúc");
    expect(periodProblem(range("2026-02-19", "2026-12-17"), NOW)).toBeNull();
    expect(periodProblem(range("", ""), NOW)).toBeNull();
    expect(periodProblem({ mode: "all", month: "", year: "", from: "", to: "" }, NOW)).toBeNull();
  });
});
