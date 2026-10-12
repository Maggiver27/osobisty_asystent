import { countdown, dayKey, dayOffset, durationLabel, formatLongDate, formatTime, relativeDay } from "./format";
import { plural } from "./plural";
import { weatherIcon, weatherKind, weatherLabel } from "./weather";

const tz = "Europe/London";

describe("format", () => {
  it("formats time in the configured zone, not the device zone", () => {
    expect(formatTime("2026-10-12T09:30:00Z", tz, "pl")).toBe("10:30"); // BST
    expect(formatTime("2026-11-02T09:30:00Z", tz, "pl")).toBe("09:30"); // GMT
    expect(formatTime("2026-10-12T09:30:00Z", "Europe/Warsaw", "en")).toBe("11:30");
  });

  it("capitalises the Polish long date", () => {
    expect(formatLongDate(new Date("2026-10-12T12:00:00Z"), tz, "pl")).toBe("Poniedziałek, 12 października 2026");
  });

  it("computes day offsets across the clock change", () => {
    const now = new Date("2026-10-24T22:30:00Z"); // 23:30 BST, sobota
    expect(dayKey(now, tz)).toBe("2026-10-24");
    expect(dayOffset("2026-10-25T23:30:00Z", now, tz)).toBe(1); // niedziela 23:30 GMT
    expect(relativeDay("2026-10-25T10:00:00Z", now, tz, "pl")).toBe("Jutro");
    expect(relativeDay("2026-10-23T10:00:00Z", now, tz, "en", true)).toBe("Yesterday, 11:00");
  });

  it("counts down to a start time", () => {
    const now = new Date("2026-10-12T08:42:00Z");
    expect(countdown("2026-10-12T10:00:00Z", now, "pl")).toBe("za 1 h 18 min");
    expect(countdown("2026-10-12T10:00:00Z", now, "en")).toBe("in 1h 18m");
    expect(countdown("2026-10-12T09:42:00Z", now, "pl")).toBe("za 1 h");
    expect(countdown("2026-10-12T08:52:00Z", now, "pl")).toBe("za 10 min");
    expect(countdown("2026-10-12T08:00:00Z", now, "pl")).toBeNull();
  });

  it("labels durations", () => {
    expect(durationLabel("2026-10-12T10:00:00Z", "2026-10-12T11:00:00Z", "pl")).toBe("1 h");
    expect(durationLabel("2026-10-12T15:00:00Z", "2026-10-12T17:30:00Z", "en")).toBe("2h 30m");
  });
});

describe("plural", () => {
  const forms: [string, string, string] = ["priorytet", "priorytety", "priorytetów"];
  it.each([
    [1, "priorytet"],
    [2, "priorytety"],
    [4, "priorytety"],
    [5, "priorytetów"],
    [12, "priorytetów"],
    [22, "priorytety"],
  ])("pl %i → %s", (n, word) => expect(plural("pl", n, forms)).toBe(word));
});

describe("weather", () => {
  it("maps WMO codes", () => {
    expect(weatherKind(0)).toBe("clear");
    expect(weatherKind(61)).toBe("rain");
    expect(weatherKind(81)).toBe("rain");
    expect(weatherKind(95)).toBe("storm");
    expect(weatherLabel(45, "pl")).toBe("Mgła");
    expect(weatherIcon(0, false)).not.toBe(weatherIcon(0, true)); // noc: księżyc zamiast słońca
  });
});
