import { describe, expect, it } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { useState } from "react";
import { fmtCost, fmtScore, fmtSecs, fmtTokens, scoreTone } from "./format";
import { Toggle, TrustBadge } from "../components/ui";

describe("format helpers", () => {
  it("formats missing values as an em dash, never as zero", () => {
    expect(fmtScore(null)).toBe("—");
    expect(fmtCost(undefined)).toBe("—");
    expect(fmtTokens(null)).toBe("—");
  });
  it("formats numbers", () => {
    expect(fmtScore(87.456)).toBe("87.5");
    expect(fmtCost(0)).toBe("$0");
    expect(fmtCost(0.0042)).toBe("$0.0042");
    expect(fmtTokens(15300)).toBe("15.3k");
    expect(fmtSecs(75)).toBe("1m 15s");
  });
  it("maps scores to tones", () => {
    expect(scoreTone(92)).toBe("good");
    expect(scoreTone(60)).toBe("mid");
    expect(scoreTone(10)).toBe("low");
    expect(scoreTone(null)).toBe("none");
  });
});

describe("components", () => {
  it("labels mock results clearly", () => {
    render(<TrustBadge trust="mock" />);
    expect(screen.getByText("Mock")).toBeTruthy();
  });
  it("toggles when its label is clicked", () => {
    function T() {
      const [v, setV] = useState(false);
      return <Toggle checked={v} onChange={setV} label="Include mock" />;
    }
    render(<T />);
    const sw = screen.getByRole("switch");
    expect(sw.getAttribute("aria-checked")).toBe("false");
    fireEvent.click(screen.getByText("Include mock"));
    expect(sw.getAttribute("aria-checked")).toBe("true");
  });
});
