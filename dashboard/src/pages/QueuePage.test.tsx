import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { SUMMARIES, mockApi } from "../testing";
import { QueuePage } from "./QueuePage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function renderQueue() {
  render(
    <MemoryRouter>
      <QueuePage />
    </MemoryRouter>,
  );
}

function rows() {
  return screen.getAllByRole("row").slice(1);
}

it("lists the claims with where each one stands", async () => {
  mockApi({ "GET /api/claims": () => SUMMARIES });
  renderQueue();
  const link = await screen.findByRole("link", { name: "CLM-1001" });
  expect(link.getAttribute("href")).toBe("/claims/CLM-1001");
  expect(rows()).toHaveLength(3);
  const declined = within(rows()[1]);
  expect(declined.getByText("Daniel Okafor")).toBeDefined();
  expect(declined.getByText("Baggage")).toBeDefined();
  expect(declined.getByText("$1,150.00")).toBeDefined();
  expect(declined.getByText("Decided")).toBeDefined();
  expect(declined.getByText("Declined")).toBeDefined();
  expect(declined.getByText("$0.00")).toBeDefined();
});

it("counts the claims in each status", async () => {
  mockApi({ "GET /api/claims": () => SUMMARIES });
  renderQueue();
  expect(await screen.findByRole("button", { name: "All 3" })).toBeDefined();
  expect(screen.getByRole("button", { name: "Waiting 2" })).toBeDefined();
  expect(screen.getByRole("button", { name: "In progress 0" })).toBeDefined();
  expect(
    screen.getByRole("button", { name: "Waiting for sign-off 0" }),
  ).toBeDefined();
  expect(screen.getByRole("button", { name: "Decided 1" })).toBeDefined();
});

it("filters the claims by status", async () => {
  mockApi({ "GET /api/claims": () => SUMMARIES });
  renderQueue();
  fireEvent.click(await screen.findByRole("button", { name: "Decided 1" }));
  expect(screen.getAllByRole("row")).toHaveLength(2);
  expect(screen.getByText("CLM-1002")).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "In progress 0" }));
  expect(screen.getByText("No claims here.")).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "All 3" }));
  expect(screen.getAllByRole("row")).toHaveLength(4);
});

it("marks a claim whose last run failed", async () => {
  mockApi({ "GET /api/claims": () => SUMMARIES });
  renderQueue();
  await screen.findByText("CLM-1003");
  expect(within(rows()[2]).getByText("Last run failed")).toBeDefined();
  expect(within(rows()[0]).queryByText("Last run failed")).toBeNull();
});

it("says when the backend isn't answering", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  renderQueue();
  expect(await screen.findByText("The backend isn't answering")).toBeDefined();
});
