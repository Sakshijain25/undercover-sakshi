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
import { IDLE, RUN, SUMMARIES, mockApi, queueRoutes, reply } from "../testing";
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

it("works as many claims as the handler asks", async () => {
  const posted: string[] = [];
  mockApi(
    queueRoutes({
      "POST /api/queue/run": (init) => {
        posted.push(typeof init?.body === "string" ? init.body : "");
        return IDLE;
      },
    }),
  );
  renderQueue();
  const field = await screen.findByRole("spinbutton", {
    name: "Claims to work",
  });
  await vi.waitFor(() => {
    expect((field as HTMLInputElement).value).toBe("2");
  });
  fireEvent.change(field, { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "Work the queue" }));
  await vi.waitFor(() => {
    expect(posted).toEqual(['{"limit":1}']);
  });
  fireEvent.change(field, { target: { value: "" } });
  expect(
    screen
      .getByRole("button", { name: "Work the queue" })
      .hasAttribute("disabled"),
  ).toBe(true);
});

it("shows the agent's to-do list for the run", async () => {
  mockApi(
    queueRoutes({
      "GET /api/queue": () => ({
        running: true,
        waiting: 1,
        run: {
          ...RUN,
          claims_worked: 3,
          todos: [
            { content: "Work CLM-1001", claim_id: "CLM-1001", status: "done" },
            {
              content: "Work CLM-1002",
              claim_id: "CLM-1002",
              status: "in_progress",
            },
            { content: "Work CLM-1003", claim_id: "CLM-1003", status: "to_do" },
            {
              content: "Work CLM-1004",
              claim_id: "CLM-1004",
              status: "left_for_handler",
            },
          ],
        },
      }),
    }),
  );
  renderQueue();
  const card = within(await screen.findByRole("region", { name: "This run" }));
  expect(card.getByText("Running")).toBeDefined();
  expect(card.getByText(/3 of 5 claims worked/)).toBeDefined();
  const items = within(
    card.getByRole("list", { name: "The agent's to-do list" }),
  ).getAllByRole("listitem");
  expect(items.map((item) => item.textContent)).toEqual([
    "DoneWork CLM-1001CLM-1001",
    "In progressWork CLM-1002CLM-1002",
    "To doWork CLM-1003CLM-1003",
    "Left for a handlerWork CLM-1004CLM-1004",
  ]);
  expect(within(items[3]).getByText("Left for a handler").className).toContain(
    "tone-rose",
  );
  expect(
    within(items[0])
      .getByRole("link", { name: "CLM-1001" })
      .getAttribute("href"),
  ).toBe("/claims/CLM-1001");
});

it("shows the summary when the run ends", async () => {
  mockApi(
    queueRoutes({
      "GET /api/queue": () => ({
        running: false,
        waiting: 1,
        run: {
          ...RUN,
          status: "finished",
          summary: "Worked five claims and paid $1,200.00.",
          finished_at: "2026-12-18T09:10:00+00:00",
        },
      }),
    }),
  );
  renderQueue();
  expect(
    await screen.findByText("Worked five claims and paid $1,200.00."),
  ).toBeDefined();
  expect(screen.getByText("Finished")).toBeDefined();
  expect(screen.getByText("The agent kept no to-do list.")).toBeDefined();
});

it("says the agent is planning before its list arrives", async () => {
  mockApi(
    queueRoutes({
      "GET /api/queue": () => ({ running: true, waiting: 2, run: RUN }),
    }),
  );
  renderQueue();
  expect(
    await screen.findByText("The agent is planning its work."),
  ).toBeDefined();
});

it("filters the claims left for a handler", async () => {
  mockApi(
    queueRoutes({
      "GET /api/claims": () => [
        ...SUMMARIES,
        { ...SUMMARIES[0], claim_id: "CLM-1004", status: "needs_handler" },
      ],
    }),
  );
  renderQueue();
  fireEvent.click(
    await screen.findByRole("button", { name: "Left for a handler 1" }),
  );
  expect(screen.getAllByRole("row")).toHaveLength(2);
});
