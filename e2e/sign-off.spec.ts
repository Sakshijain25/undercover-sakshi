import { expect, test } from "@playwright/test";
import { addStep, decide } from "./api";

test("a payout over the limit waits for a handler's sign-off", async ({
  page,
  request,
}) => {
  await decide(request, "CLM-1012", "approve", 1500);
  const payment = await request.post("/api/claims/CLM-1012/payment", {
    data: { amount: 1500 },
  });
  expect(payment.status()).toBe(409);
  await addStep(request, "CLM-1012", "refused", "Payment of $1,500.00 refused");

  await page.goto("/claims/CLM-1012");
  await expect(page.locator(".claim-header")).toContainText(
    "Waiting for sign-off",
  );
  await expect(page.locator(".step-refused")).toContainText(
    "Payment of $1,500.00 refused",
  );
  const paymentCard = page.getByRole("region", { name: "Payment" });
  await expect(paymentCard).toContainText(
    "Payment waits for a handler's sign-off.",
  );

  const signOff = page.getByRole("button", { name: "Sign off and pay" });
  await expect(signOff).toBeDisabled();
  await page
    .getByLabel("Signing off as")
    .selectOption({ label: "Dana Whitfield" });
  await signOff.click();

  await expect(paymentCard).toContainText("Paid $1,500.00");
  await expect(paymentCard).toContainText("signed off by Dana Whitfield");
  await expect(page.locator(".claim-header")).toContainText("Decided");

  await page.goto("/");
  const row = page.locator("tbody tr", {
    has: page.getByRole("link", { name: "CLM-1012" }),
  });
  await expect(row).toContainText("Decided");
  await expect(row).toContainText("Approved");
});
