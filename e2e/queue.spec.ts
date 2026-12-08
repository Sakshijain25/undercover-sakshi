import { expect, test } from "@playwright/test";

test("the queue lists every claim and opens each one", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("tbody tr")).toHaveCount(25);
  await expect(page.getByRole("button", { name: "All 25" })).toBeVisible();
  const row = page.locator("tbody tr", {
    has: page.getByRole("link", { name: "CLM-1005" }),
  });
  await expect(row).toContainText("Oliver Grant");
  await expect(row).toContainText("Passport");
  await expect(row).toContainText("$243.00");
  await expect(row).toContainText("Waiting");

  await page.getByRole("link", { name: "CLM-1005" }).click();
  await expect(page).toHaveURL(/\/claims\/CLM-1005$/);
  await expect(
    page.getByRole("heading", {
      name: "Passport eaten by a giraffe at breakfast",
    }),
  ).toBeVisible();
});

test("the status pills filter the queue", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /^Waiting \d+$/ }).click();
  await expect(page.locator("tbody tr").first()).toContainText("Waiting");
  await page.getByRole("button", { name: /^All \d+$/ }).click();
  await expect(page.locator("tbody tr")).toHaveCount(25);
});
