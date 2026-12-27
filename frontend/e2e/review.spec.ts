import { expect, type Page, test } from "@playwright/test";

const samples = "../backend/samples/pdf";

test.beforeEach(async ({ page }, { config }) => {
  await page.goto("/");
  await page.getByLabel("Access key").fill(String(config.metadata.key));
  await page.getByRole("button", { name: "Enter" }).click();
  await expect(page.getByRole("button", { name: "Upload PDF" })).toBeVisible();
});

async function upload(page: Page, sample: string) {
  await page.getByLabel("PDF files").setInputFiles(`${samples}/${sample}.pdf`);
}

test("a wrong key is rejected", async ({ page }) => {
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();
  await page.getByLabel("Access key").fill("not the key");
  await page.getByRole("button", { name: "Enter" }).click();
  await expect(page.getByRole("alert")).toHaveText("That key isn't right.");
});

test("fix a wrong total, approve and export", async ({ page }) => {
  await upload(page, "miscalculated");
  const total = page.getByLabel("Total", { exact: true });
  await expect(total).toHaveValue("650.00");
  await expect(total).toHaveAccessibleDescription("Bases, VAT and withholding add up to 605.00.");
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeDisabled();

  await total.fill("605,00");
  await page.getByRole("button", { name: "Save and check" }).click();
  await expect(total).toHaveValue("605.00");
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(page.getByText("Approved.")).toBeVisible();
  await expect(total).toBeDisabled();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export approved to Excel" }).click();
  expect((await download).suggestedFilename()).toBe("invoices.xlsx");
});

test("a scan is read and the same file is not added twice", async ({ page }) => {
  await upload(page, "workshop-scan");
  await expect(page.getByLabel("Supplier", { exact: true })).toHaveValue(
    "Carpintería Los Tablones SL",
  );
  await page.goto("/#/");
  await upload(page, "workshop-scan");
  await expect(page.getByRole("status")).toContainText("already uploaded");
  // It opens the invoice that was there.
  await expect(page.getByLabel("Invoice number")).toHaveValue("87/2026");
});

test("add and remove VAT lines", async ({ page }) => {
  await upload(page, "wholesaler");
  await page.getByRole("button", { name: "Remove line 2" }).click();
  await page.getByRole("button", { name: "Save and check" }).click();
  await expect(page.getByText("Bases, VAT and withholding add up to 295.78.")).toBeVisible();

  await page.getByRole("button", { name: "Add VAT line" }).click();
  await page.getByLabel("Base, line 2").fill("121");
  await page.getByLabel("VAT, line 2").fill("25,41");
  await page.getByRole("button", { name: "Save and check" }).click();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeEnabled();
});

test("reject, find and reopen", async ({ page }) => {
  await upload(page, "freelancer");
  await page.getByRole("button", { name: "Reject" }).click();
  await page.getByLabel("Status").selectOption("rejected");
  await page.getByLabel(/Search/).fill("F-26");
  await page.getByRole("link", { name: /Lucía Ejemplo Prueba/ }).click();
  await page.getByRole("button", { name: "Reopen" }).click();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeEnabled();
});

test("review on a phone @phone", async ({ page, isMobile }) => {
  test.skip(!isMobile);
  await upload(page, "shop");
  await expect(page.getByRole("link", { name: "Open the PDF" })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
  await page.getByRole("link", { name: "Back to the list" }).click();
  await expect(page.getByRole("link", { name: /Papelería La Grapa Azul SL/ })).toBeVisible();
});
