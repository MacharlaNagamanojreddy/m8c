import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import SplashIntro, { replayIntro } from "./SplashIntro";

describe("SplashIntro", () => {
  beforeEach(() => sessionStorage.clear());
  afterEach(() => vi.useRealTimers());

  it("plays once per session and can be skipped with a click", () => {
    render(<SplashIntro />);
    expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
    expect(screen.getByAltText("M8C")).toHaveAttribute("src", "/logo.svg");
    fireEvent.click(screen.getByTestId("splash-intro"));
    expect(sessionStorage.getItem("m8c.intro.seen")).toBe("1");
  });

  it("does not play again in the same session", () => {
    sessionStorage.setItem("m8c.intro.seen", "1");
    render(<SplashIntro />);
    expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument();
  });

  it("closes by itself", () => {
    vi.useFakeTimers();
    render(<SplashIntro />);
    act(() => {
      vi.advanceTimersByTime(2500);
    });
    expect(sessionStorage.getItem("m8c.intro.seen")).toBe("1");
  });

  it("can be replayed on request", () => {
    sessionStorage.setItem("m8c.intro.seen", "1");
    render(<SplashIntro />);
    expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument();
    act(() => replayIntro());
    expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
  });
});
