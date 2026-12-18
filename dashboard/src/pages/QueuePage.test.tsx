import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { RUN, SUMMARIES, mockApi, queueRoutes, reply } from "../testing";
import { QueuePage } from "./QueuePage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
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
  mockApi(queueRoutes());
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
  mockApi(queueRoutes());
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
  mockApi(queueRoutes());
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
  mockApi(queueRoutes());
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

it("works the queue", async () => {
  let running = false;
  const posted: string[] = [];
  const state = () => ({
    running,
    waiting: 2,
    run: running ? { ...RUN, limit: 2, todos: [] } : null,
  });
  const calls = mockApi(
    queueRoutes({
      "POST /api/queue/run": (init) => {
        posted.push(typeof init?.body === "string" ? init.body : "");
        running = true;
        return state();
      },
      "GET /api/queue": state,
    }),
  );
  renderQueue();
  const button = await screen.findByRole("button", { name: "Work the queue" });
  fireEvent.click(button);
  expect(
    await screen.findByText("Working the queue, 0 of 2 claims started"),
  ).toBeDefined();
  expect(posted).toEqual(['{"limit":2}']);
  expect(calls).toContain("POST /api/queue/run");
  expect(button.hasAttribute("disabled")).toBe(true);
});

it("says why the queue didn't start", async () => {
  mockApi(
    queueRoutes({
      "POST /api/queue/run": () =>
        reply(409, { detail: "The queue is already being worked" }),
    }),
  );
  renderQueue();
  fireEvent.click(
    await screen.findByRole("button", { name: "Work the queue" }),
  );
  expect(
    await screen.findByText("The queue is already being worked"),
  ).toBeDefined();
});

it("can't work a queue with nothing waiting", async () => {
  mockApi(
    queueRoutes({
      "GET /api/claims": () =>
        SUMMARIES.map((c) => ({ ...c, status: "decided" })),
    }),
  );
  renderQueue();
  await screen.findByRole("button", { name: "Decided 3" });
  expect(
    screen
      .getByRole("button", { name: "Work the queue" })
      .hasAttribute("disabled"),
  ).toBe(true);
});

it("keeps up to date while the queue is worked, then stops checking", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let reads = 0;
  const calls = mockApi(
    queueRoutes({
      "GET /api/claims": () => {
        reads += 1;
        return reads === 1
          ? SUMMARIES
          : SUMMARIES.map((c) => ({ ...c, status: "decided" }));
      },
      "GET /api/queue": () => ({
        running: reads === 1,
        waiting: 2,
        run: { ...RUN, claims_worked: 1, limit: 2 },
      }),
    }),
  );
  renderQueue();
  await screen.findByText("Working the queue, 1 of 2 claims started");
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(
    await screen.findByRole("button", { name: "Decided 3" }),
  ).toBeDefined();
  const checked = calls.length;
  await act(() => vi.advanceTimersByTimeAsync(6000));
  expect(calls).toHaveLength(checked);
});
