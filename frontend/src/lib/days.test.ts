import { addDays, addMonths, diffDays, monthEnd, monthGrid, ranges, weekdayIndex } from "./days";

describe("dni bez stref czasowych", () => {
  it("dodaje dni przez zmianę czasu i koniec roku", () => {
    expect(addDays("2026-10-24", 2)).toBe("2026-10-26"); // 25.10 zmiana czasu w UK
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2028-03-01", -1)).toBe("2028-02-29");
    expect(diffDays("2026-11-01", "2026-10-25")).toBe(7);
  });

  it("liczy miesiące i ich końce", () => {
    expect(addMonths("2026-01-31", 1)).toBe("2026-02-01");
    expect(monthEnd("2026-02-10")).toBe("2026-02-28");
    expect(monthEnd("2028-02-10")).toBe("2028-02-29");
  });

  it("siatka miesiąca zaczyna się w poniedziałek i ma 6 tygodni", () => {
    const grid = monthGrid("2026-10-12");
    expect(grid).toHaveLength(42);
    expect(grid[0]).toBe("2026-09-28");
    expect(weekdayIndex(grid[0])).toBe(0);
    expect(grid).toContain("2026-10-31");
  });

  it("skleja dni w ciągłe zakresy", () => {
    expect(ranges(["2026-10-16", "2026-10-14", "2026-10-15", "2026-10-20", "2026-10-15"])).toEqual([
      ["2026-10-14", "2026-10-16"],
      ["2026-10-20", "2026-10-20"],
    ]);
    expect(ranges([])).toEqual([]);
  });
});
