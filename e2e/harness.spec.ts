import { expect, test } from "@playwright/test";
import { addStep } from "./api";

const RUN = {
  queue_run_id: "e2e-run",
  status: "running",
  limit: 5,
  claims_worked: 2,
  todos: [
    { content: "Work CLM-1001", claim_id: "CLM-1001", status: "done" },
    { content: "Work CLM-1002", claim_id: "CLM-1002", status: "in_progress" },
    { content: "Work CLM-1003", claim_id: "CLM-1003", status: "to_do" },
    {
      content: "Work CLM-1004",
      claim_id: "CLM-1004",
      status: "left_for_handler",
    },
  ],
  summary: null as string | null,
  started_at: "2026-12-18T09:00:00+00:00",
  finished_at: null,
};

// The tests never start the agent, so the queue's answer is mocked here.
test("the queue shows the agent's to-do list and its summary", async ({
  page,
}) => {
  let run = RUN;
  await page.route("**/api/queue", (route) =>
    route.fulfill({
      json: { running: run.status === "running", waiting: 20, run },
    }),
  );
  await page.goto("/");
  const card = page.getByRole("region", { name: "This run" });
  await expect(card).toContainText("Running");
  await expect(card).toContainText("2 of 5 claims worked");
  const items = card.getByRole("list", { name: "The agent's to-do list" });
  await expect(items.getByRole("listitem")).toHaveText([
    /Done\s*Work CLM-1001/,
    /In progress\s*Work CLM-1002/,
    /To do\s*Work CLM-1003/,
    /Left for a handler\s*Work CLM-1004/,
  ]);
  await expect(
    page.getByText("Working the queue, 2 of 5 claims"),
  ).toBeVisible();

  run = {
    ...RUN,
    status: "finished",
    claims_worked: 5,
    summary: "Worked five claims; one is left for a handler.",
  };
  await expect(card).toContainText(
    "Worked five claims; one is left for a handler.",
    { timeout: 5000 },
  );
  await expect(card).toContainText("Finished");
});

test("Work the queue asks for the number of claims in the field", async ({
  page,
}) => {
  let posted: unknown;
  await page.route("**/api/queue/run", async (route) => {
    posted = route.request().postDataJSON();
    await route.fulfill({
      status: 409,
      json: { detail: "Not in the end-to-end tests" },
    });
  });
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(25);
  const waiting = await page
    .getByRole("button", { name: /^Waiting \d+$/ })
    .textContent();
  const field = page.getByLabel("Claims to work");
  await expect(field).toHaveValue(/\d+/);
  expect(waiting).toContain(await field.inputValue());
  await field.fill("3");
  await page.getByRole("button", { name: "Work the queue" }).click();
  await expect(page.getByText("Not in the end-to-end tests")).toBeVisible();
  expect(posted).toEqual({ limit: 3 });
});

test("a claim that fails twice is left for a handler", async ({
  page,
  request,
}) => {
  for (const error of ["Timed out", "Timed out again"]) {
    const started = await request.post("/api/claims/CLM-1020/runs", {
      data: { queue_run_id: "" },
    });
    const { run_id: runId } = (await started.json()) as { run_id: string };
    const ended = await request.post(`/api/claims/CLM-1020/runs/${runId}/end`, {
      data: { error },
    });
    expect(ended.ok()).toBe(true);
  }
  await page.goto("/claims/CLM-1020");
  await expect(page.locator(".claim-header")).toContainText(
    "Left for a handler",
  );
  await expect(
    page.getByText(/couldn't finish this claim in 2 tries/),
  ).toContainText("Timed out again");
  await expect(page.getByRole("button", { name: "Run agent" })).toBeVisible();

  await page.getByRole("link", { name: "Back to the queue" }).click();
  await page.getByRole("button", { name: /^Left for a handler \d+$/ }).click();
  await expect(page.locator("tbody tr")).toContainText(["CLM-1020"]);
});

test("a claim shows the sections the agent read", async ({ page, request }) => {
  await addStep(
    request,
    "CLM-1021",
    "read",
    "Read claims manual 9. Repeat claims",
  );
  await addStep(
    request,
    "CLM-1021",
    "read",
    "Read policy wording 4. Baggage Delay",
  );
  await page.goto("/claims/CLM-1021");
  const read = page.getByRole("region", { name: "What the agent read" });
  await expect(read.getByRole("listitem")).toHaveText([
    "Claims manual 9. Repeat claims",
    "Policy wording 4. Baggage Delay",
  ]);
});
