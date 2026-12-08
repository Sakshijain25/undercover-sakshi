import { expect, test } from "@playwright/test";

test("the backend is up and the dashboard opens on the queue", async ({
  page,
  request,
}) => {
  expect((await request.get("/api/health")).ok()).toBe(true);
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Claims queue" }),
  ).toBeVisible();
});
