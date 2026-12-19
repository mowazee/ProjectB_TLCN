import { describe, expect, it } from "vitest";

import { shortTitle, titleLines } from "./DocTitle";

describe("titleLines (v0.23: 2 dòng × 50 ký tự)", () => {
  it("tiêu đề ngắn: một dòng, giữ nguyên", () => {
    expect(titleLines("Hợp đồng 01")).toEqual(["Hợp đồng 01"]);
  });

  it("ngắt theo từ, mỗi dòng ≤ 50 ký tự, dư thì '…'", () => {
    const t =
      "Hợp đồng cung cấp dịch vụ bảo trì hệ thống máy chủ cho Công ty Cổ phần ABC chi nhánh Hà Nội năm 2026 theo đơn đặt hàng số 15";
    const lines = titleLines(t);
    expect(lines).toHaveLength(2);
    lines.forEach((l) => expect(l.length).toBeLessThanOrEqual(50));
    expect(lines[0]).toBe("Hợp đồng cung cấp dịch vụ bảo trì hệ thống máy chủ");
    expect(lines[1].endsWith("…")).toBe(true);
  });

  it("vừa đủ 2 dòng: không có '…'", () => {
    const lines = titleLines(`${"a".repeat(30)} ${"b".repeat(30)}`);
    expect(lines).toEqual(["a".repeat(30), "b".repeat(30)]);
  });

  it("chuỗi liền không dấu cách: cắt cứng 50 ký tự mỗi dòng", () => {
    const lines = titleLines(`Hóa đơn HDN01 - test lô ${"a".repeat(200)}`);
    expect(lines[0]).toBe("Hóa đơn HDN01 - test lô");
    expect(lines[1]).toBe(`${"a".repeat(49)}…`);
  });

  it("shortTitle: một dòng tối đa 100 ký tự", () => {
    expect(shortTitle("Ngắn")).toBe("Ngắn");
    const s = shortTitle("x".repeat(150));
    expect(s).toHaveLength(100);
    expect(s.endsWith("…")).toBe(true);
  });
});
