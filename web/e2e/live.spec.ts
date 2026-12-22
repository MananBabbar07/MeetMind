import { expect, test } from "@playwright/test";

test("live page consent gate, start, live question, and handoff", async ({ page }) => {
  await page.addInitScript(() => {
    const fakeStream = new MediaStream();
    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getDisplayMedia: async () => fakeStream,
        getUserMedia: async () => fakeStream,
      },
    });
  });

  await page.goto("/login");
  await page.getByLabel("Email").fill("owner@meetmind.example.com");
  await page.getByLabel("Password").fill("DemoPassword123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/meetings/);

  await page.getByRole("link", { name: "Live", exact: true }).click();
  await expect(page).toHaveURL(/\/live/);
  await expect(page.getByText(/You \(mic\)/i)).toBeVisible();

  await page.getByLabel("Live meeting title").fill("Playwright Live Test");
  await page.getByRole("button", { name: "Start Live Capture" }).click();
  await expect(page.getByText(/Recording consent must be acknowledged/i)).toBeVisible();

  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Start Live Capture" }).click();
  await expect(page.getByText(/Recording Live/i)).toBeVisible({ timeout: 10000 });

  await page.getByRole("textbox", { name: "Live question" }).fill("What did we decide?");
  await page.getByRole("button", { name: "Stop & Process" }).click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f-]+$/, { timeout: 20000 });
});
