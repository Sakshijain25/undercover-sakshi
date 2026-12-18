import { expect, test } from "@playwright/test";

test("a claim shows in full, with its policy and the customer's history", async ({
  page,
}) => {
  await page.goto("/claims/CLM-1001");
  const claim = page.getByRole("region", { name: "The claim" });
  await expect(claim.locator("blockquote")).toContainText(
    "My flight home from Rome on June 18",
  );
  await expect(claim.locator("table.items tbody tr")).toHaveCount(3);
  await expect(claim.locator("tfoot")).toContainText("$420.00");
  await expect(claim.locator(".documents li")).toHaveCount(4);
  await expect(page.getByRole("region", { name: /The policy/ })).toContainText(
    "UnderCover Premium",
  );
  await expect(
    page.getByRole("region", { name: "The customer" }),
  ).toContainText("CLM-0412");
  await expect(
    page.getByRole("region", { name: "The agent's decision" }),
  ).toContainText("The agent hasn't decided this claim yet.");
});

test("both sets of the agent's instructions are read only", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Agent's instructions" }).click();
  await expect(page.locator("pre.instructions")).toHaveCount(2);
  await expect(
    page.getByRole("heading", { name: "Running the queue" }),
  ).toBeVisible();
  await expect(page.locator("pre.instructions").last()).toContainText(
    "# Working a claim",
  );
  await expect(page.getByText("Read only")).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
});
