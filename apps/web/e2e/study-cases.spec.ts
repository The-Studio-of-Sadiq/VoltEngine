import { expect, test } from "@playwright/test";

test("study cases are saved, run together and compared", async ({ page }) => {
  await page.goto("/");
  const save = async (name: string) => {
    await page.getByLabel("Study case name").fill(name);
    await page.getByLabel("Study case name").press("Enter");
    await expect(page.getByLabel(new RegExp(`Open case ${name.toLowerCase()}`))).toBeVisible();
  };
  await save("Before");
  await page.locator(".view-tab[data-view=data]").click();
  await page.locator(".sheet-tabs button", { hasText: "Loads" }).click();
  const active = page.getByLabel("Active, MW, Factory Load");
  await active.fill("0.4");
  await active.press("Enter");
  await expect(active).toHaveValue("0.4");
  await save("After");
  await page.getByRole("button", { name: "Run and compare cases" }).click();
  await page.getByRole("button", { name: "Run all cases" }).click();
  await expect(page.locator(".study-status").first()).toHaveText("2 of 2 solved", { timeout: 30_000 });
  await page.getByLabel("First case").selectOption({ label: "Before" });
  await page.getByLabel("Second case").selectOption({ label: "After" });
  const rows = page.locator(".page-card", { hasText: "Compare two cases" }).locator("tbody tr");
  await expect(rows.first()).toBeVisible();
  await expect(page.locator(".page-card", { hasText: "Compare two cases" })).toContainText("Loading, %");
});

test("panels grow away from their edge and stay that size after a reload", async ({ page }) => {
  await page.goto("/");
  const width = (name: string) => page.locator(name).evaluate((node) => Math.round(node.getBoundingClientRect().width));
  const drag = async (name: string, by: number) => {
    const box = (await page.locator(`.app-shell > .resize-handle.${name === ".left-panel" ? "e" : "w"}`).boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + 200);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2 + by, box.y + 200, { steps: 4 });
    await page.mouse.up();
  };
  const [left, right] = [await width(".left-panel"), await width(".right-panel")];
  await drag(".left-panel", 40);
  await drag(".right-panel", -40);
  expect(await width(".left-panel")).toBe(left + 40);
  expect(await width(".right-panel")).toBe(right + 40);
  await page.getByRole("button", { name: "Collapse left panel" }).click();
  await expect.poll(() => width(".left-panel")).toBeLessThan(2);
  await page.getByRole("button", { name: "Expand left panel" }).click();
  await expect.poll(() => width(".left-panel")).toBe(left + 40);
  await page.reload();
  await expect.poll(() => width(".right-panel")).toBe(right + 40);
});

test("the industrial plant example opens and solves", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Benchmarks" }).or(page.locator("[data-nav=benchmarks]")).first().click();
  await page.getByRole("button", { name: "Industrial plant" }).click();
  await expect(page.locator(".project-head")).toContainText(/industrial plant/i);
  await page.keyboard.press("F5");
  await expect(page.locator(".study-status").first()).toContainText(/violation|within|no /i, { timeout: 30_000 });
  await page.screenshot({ path: "test-results/plant.png" });
});
