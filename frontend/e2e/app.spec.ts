import { readFileSync } from "node:fs";

import { expect, test } from "@playwright/test";

test("public template -> validate -> preview -> ZIP download", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Terraform Generator" })).toBeVisible();

  // Step 1 — Setup
  await page.getByLabel(/Project name/i).fill("e2e-web");
  await page.getByLabel(/Region/i).fill("us-east-1");
  await page.getByLabel(/Starter template/i).selectOption("aws-basic-web-server::public");
  await page.getByLabel(/AMI image/i).selectOption("amazon-linux-2023");
  await page.getByLabel(/Instance type/i).fill("t3.micro");
  await page.getByLabel(/Ingress CIDR/i).fill("203.0.113.0/24");
  await page.getByLabel(/Ports/i).fill("80,443");

  await page.getByRole("button", { name: "Apply template" }).click();
  await expect(page.getByText(/Added:/)).toBeVisible();

  // Step 2 — Resources + validation
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.locator("strong").filter({ hasText: "EC2 instance" })).toBeVisible();
  await page.getByRole("button", { name: "Validate" }).click();
  await expect(page.getByText("Validation passed.")).toBeVisible();

  // Step 3 — Review/preview (including the aws_ami data source file)
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: "Generate preview" }).click();
  await expect(page.getByText(/Generated \d+ file/)).toBeVisible();
  await expect(page.getByRole("button", { name: "data.tf", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "versions.tf", exact: true }).click();
  await expect(page.locator("pre")).toContainText('required_version = ">= 1.5.0"');

  // Step 4 — Download
  await page.getByRole("button", { name: "Next" }).click();
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download ZIP" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/e2e-web\.zip$/);

  const path = await download.path();
  expect(path).toBeTruthy();
  const buffer = readFileSync(path as string);
  expect(buffer.subarray(0, 2).toString()).toBe("PK");
  expect(buffer.length).toBeGreaterThan(500);
});