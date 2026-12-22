import { expect, test } from "@playwright/test";

function buildFixtureWav(): Buffer {
  const sampleRate = 16000;
  const numSamples = sampleRate * 2;
  const dataSize = numSamples * 2;
  const buffer = Buffer.alloc(44 + dataSize);
  buffer.write("RIFF", 0);
  buffer.writeUInt32LE(36 + dataSize, 4);
  buffer.write("WAVE", 8);
  buffer.write("fmt ", 12);
  buffer.writeUInt32LE(16, 16);
  buffer.writeUInt16LE(1, 20);
  buffer.writeUInt16LE(1, 22);
  buffer.writeUInt32LE(sampleRate, 24);
  buffer.writeUInt32LE(sampleRate * 2, 28);
  buffer.writeUInt16LE(2, 32);
  buffer.writeUInt16LE(16, 34);
  buffer.write("data", 36);
  buffer.writeUInt32LE(dataSize, 40);
  return buffer;
}

test("login, upload, approve, finalize, ask question, jump to citation, and delete", async ({
  page,
}) => {
  const uniqueTitle = `E2E Pipeline Meeting ${Date.now()}`;

  await page.goto("/login");
  await page.getByLabel("Email").fill("owner@meetmind.example.com");
  await page.getByLabel("Password").fill("DemoPassword123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/meetings/);

  await page.getByLabel("Meeting title").fill(uniqueTitle);
  await page.getByLabel("Audio file").setInputFiles({
    name: "e2e.wav",
    mimeType: "audio/wav",
    buffer: buildFixtureWav(),
  });
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create & Upload" }).click();

  const meetingLink = page.getByRole("link", { name: new RegExp(uniqueTitle) });
  await expect(meetingLink).toBeVisible({ timeout: 20000 });
  await meetingLink.click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f-]+$/);
  await expect(page.getByText("awaiting_approval")).toBeVisible({ timeout: 20000 });

  await page.getByRole("button", { name: "Bulk Approve" }).click();
  await expect(page.getByRole("button", { name: "Finalize & Embed" })).toBeVisible({
    timeout: 15000,
  });
  await page.getByRole("button", { name: "Finalize & Embed" }).click();
  await expect(page.getByText("finalized")).toBeVisible({ timeout: 15000 });

  await page.getByRole("link", { name: "Ask" }).click();
  await expect(page).toHaveURL(/\/ask/);
  await page
    .getByRole("textbox", { name: "Question" })
    .fill("What did we decide about the pipeline?");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await expect(page.getByText(/Based on your meetings/i)).toBeVisible({ timeout: 15000 });

  await page.locator('a[href*="/meetings/"][href*="?t="]').first().click();
  await expect(page).toHaveURL(/\/meetings\/.+\?t=\d+/);
  await expect(page.getByRole("heading", { name: /^Transcript/ })).toBeVisible();

  await page.goto("/meetings");
  await expect(page.getByRole("link", { name: new RegExp(uniqueTitle) })).toBeVisible({
    timeout: 10000,
  });
  await page.getByRole("link", { name: new RegExp(uniqueTitle) }).click();
  await expect(page).toHaveURL(/\/meetings\/[0-9a-f-]+$/);
  await page.getByRole("button", { name: "Delete Meeting" }).click();
  await expect(page).toHaveURL(/\/meetings$/);
  await expect(page.getByRole("link", { name: new RegExp(uniqueTitle) })).toHaveCount(0);
});
