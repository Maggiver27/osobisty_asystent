import { render, screen } from "@testing-library/react";

import { LangProvider } from "../lib/i18n";
import { BriefingCard } from "./BriefingCard";

const data = { priorities: 5, meetings: 1, follow_ups: 2, new_messages: 12, progress: 0.4, message: "" };

describe("BriefingCard", () => {
  it("greets by name with Polish plurals", () => {
    render(
      <LangProvider lang="pl">
        <BriefingCard data={data} name="Marek" now={new Date("2026-10-12T07:12:00Z")} tz="Europe/London" />
      </LangProvider>,
    );
    expect(screen.getByText("Dzień dobry, Marek.")).toBeInTheDocument();
    expect(screen.getByText("Masz dziś 5 priorytetów, 1 spotkanie i 2 follow-upy.")).toBeInTheDocument();
  });

  it("speaks English", () => {
    render(
      <LangProvider lang="en">
        <BriefingCard data={data} name="" now={new Date("2026-10-12T19:00:00Z")} tz="Europe/London" />
      </LangProvider>,
    );
    expect(screen.getByText("Good evening.")).toBeInTheDocument();
  });
});
