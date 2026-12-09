import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import SplashIntro, { replayIntro } from "./SplashIntro";

describe("SplashIntro", () => {
  beforeEach(() => sessionStorage.clear());

  it("plays on every load and can be skipped with a click", async () => {
    render(<SplashIntro />);
    expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
    expect(screen.getByAltText("M8C")).toHaveAttribute("src", "/app-logo.png");
    fireEvent.click(screen.getByTestId("splash-intro"));
    await waitFor(() => expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument());
  });

  it("plays again on the next load (hard refresh)", () => {
    const first = render(<SplashIntro />);
    first.unmount();
    render(<SplashIntro />);
    expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
  });

  it("stays off when automation asks to skip it", () => {
    sessionStorage.setItem("m8c.intro.skip", "1");
    render(<SplashIntro />);
    expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument();
  });

  it("closes by itself", async () => {
    render(<SplashIntro />);
    await waitFor(() => expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument(), {
      timeout: 6000,
    });
  }, 10000);

  it("can be replayed on request", () => {
    sessionStorage.setItem("m8c.intro.skip", "1");
    render(<SplashIntro />);
    expect(screen.queryByTestId("splash-intro")).not.toBeInTheDocument();
    act(() => replayIntro());
    expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
  });

  it("still plays for people who prefer reduced motion (as a calm fade)", () => {
    const original = window.matchMedia;
    window.matchMedia = ((q: string) => ({
      matches: q.includes("reduce"),
      media: q,
      addEventListener() {},
      removeEventListener() {},
      addListener() {},
      removeListener() {},
      onchange: null,
      dispatchEvent: () => false,
    })) as typeof window.matchMedia;
    try {
      render(<SplashIntro />);
      expect(screen.getByTestId("splash-intro")).toBeInTheDocument();
    } finally {
      window.matchMedia = original;
    }
  });
});
