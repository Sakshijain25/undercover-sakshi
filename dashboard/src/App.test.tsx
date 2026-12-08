import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { SUMMARIES, mockApi } from "./testing";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("opens on the queue, with a way to the instructions", async () => {
  mockApi({ "GET /api/claims": () => SUMMARIES });
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
  const link = screen.getByRole("link", { name: "Agent's instructions" });
  expect(link.getAttribute("href")).toBe("/instructions");
});
