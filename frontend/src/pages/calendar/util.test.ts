import type { Occurrence } from "../../lib/calendar";
import { coversDay, isoWeek, layoutDay, segmentFor, step, viewRange, visibleDays } from "./util";

const occ = (start: string, end: string, extra: Partial<Occurrence> = {}) => ({ id: Math.random(), start, end, all_day: false, ...extra }) as Occurrence;

describe("widoki kalendarza", () => {
  it("tydzień od poniedziałku albo od niedzieli", () => {
    expect(visibleDays("week", "2026-10-14", "monday")[0]).toBe("2026-10-12");
    expect(visibleDays("week", "2026-10-14", "sunday")[0]).toBe("2026-10-11");
    expect(visibleDays("workweek", "2026-10-18", "sunday")).toEqual(["2026-10-12", "2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"]);
    expect(viewRange("month", "2026-10-14", "monday")).toEqual(["2026-09-28", "2026-11-09"]);
    expect(viewRange("year", "2026-10-14", "monday")).toEqual(["2026-01-01", "2027-01-01"]);
    expect(step("3days", "2026-10-14", -1)).toBe("2026-10-11");
    expect(visibleDays("3days", "2026-10-14", "monday", 5)).toHaveLength(5);
    expect(viewRange("3days", "2026-10-14", "monday", 14)).toEqual(["2026-10-14", "2026-10-28"]);
    expect(step("3days", "2026-10-14", 1, 10)).toBe("2026-10-24");
    expect(visibleDays("3days", "2026-10-14", "monday", 40)).toHaveLength(14);
    expect(step("month", "2026-01-31", 1)).toBe("2026-02-01");
  });

  it("fragmenty wydarzeń w dniach (nocka przez północ, zmiana czasu)", () => {
    const night = occ("2026-10-16T18:00:00+01:00", "2026-10-17T06:00:00+01:00");
    expect(segmentFor(night, "2026-10-16", "Europe/London")).toEqual({ start: 1080, end: 1440, before: false, after: true });
    expect(segmentFor(night, "2026-10-17", "Europe/London")).toEqual({ start: 0, end: 360, before: true, after: false });
    expect(segmentFor(night, "2026-10-18", "Europe/London")).toBeNull();
    // Ta sama chwila oglądana z Warszawy jest godzinę później.
    expect(segmentFor(occ("2026-10-20T09:00:00+01:00", "2026-10-20T10:00:00+01:00"), "2026-10-20", "Europe/Warsaw")?.start).toBe(600);
    expect(coversDay(occ("2026-12-22", "2027-01-03", { all_day: true }), "2027-01-02")).toBe(true);
    expect(coversDay(occ("2026-12-22", "2027-01-03", { all_day: true }), "2027-01-03")).toBe(false);
  });

  it("nachodzące wydarzenia dostają kolumny", () => {
    const a = { occ: occ("a", "a"), start: 540, end: 600, before: false, after: false };
    const b = { occ: occ("b", "b"), start: 570, end: 630, before: false, after: false };
    const c = { occ: occ("c", "c"), start: 600, end: 660, before: false, after: false };
    const d = { occ: occ("d", "d"), start: 700, end: 720, before: false, after: false };
    const out = layoutDay([a, b, c, d]);
    const byStart = Object.fromEntries(out.map((s) => [s.start, [s.col, s.cols]]));
    expect(byStart).toEqual({ 540: [0, 2], 570: [1, 2], 600: [0, 2], 700: [0, 1] });
  });

  it("numer tygodnia ISO", () => {
    expect(isoWeek("2026-01-01")).toBe(1);
    expect(isoWeek("2026-10-12")).toBe(42);
    expect(isoWeek("2027-01-01")).toBe(53);
  });
});
