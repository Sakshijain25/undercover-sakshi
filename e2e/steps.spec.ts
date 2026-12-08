import { expect, test } from "@playwright/test";
import { addStep, decide } from "./api";

test("the agent's steps appear as they happen", async ({ page, request }) => {
  await decide(request, "CLM-1009", "approve", 980);
  await page.goto("/claims/CLM-1009");
  await expect(page.locator(".claim-header")).toContainText("In progress");
  await expect(page.getByText("The agent is working")).toBeVisible();

  await addStep(request, "CLM-1009", "action", "Read policy POL-2009");
  await expect(page.getByText("Read policy POL-2009")).toBeVisible({
    timeout: 2000,
  });

  const paid = await request.post("/api/claims/CLM-1009/payment", {
    data: { amount: 980 },
  });
  expect(paid.ok()).toBe(true);
  await expect(page.locator(".claim-header")).toContainText("Decided");
  await expect(page.getByText("The agent is working")).toBeHidden();
  await expect(page.getByRole("region", { name: "Payment" })).toContainText(
    "Paid $980.00",
  );
  await expect(
    page.getByRole("region", { name: "The agent's decision" }),
  ).toContainText("The wording covers the loss and the documents support it.");
  await expect(
    page.getByRole("region", { name: /Draft message to the customer/ }),
  ).toContainText("Dear customer, we've approved your claim.");
});
