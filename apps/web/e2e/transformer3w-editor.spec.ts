import { expect, test, type Page } from "@playwright/test";

async function gotoApp(page: Page): Promise<void> {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator(".titlebar")).toBeVisible();
  await expect
    .poll(() => page.locator(".react-flow__node").count(), { timeout: 30_000 })
    .toBeGreaterThan(0);
  expect(errors, `page errors on load: ${errors.join("; ")}`).toEqual([]);
}

test("three-winding transformer editor: tap moves LV, vector group sets shifts, results load", async ({ page }) => {
  await gotoApp(page);
  await expect(page.locator(".solver-chip")).toContainText("Solver ready", { timeout: 60_000 });

  await page.getByLabel("More equipment").click();
  await page.locator('[data-kind="transformer3w"]').click();
  await page.locator('.react-flow__node[data-id="bus-11kv"] .sld-hit').click();
  await page.locator('.react-flow__node[data-id="bus-04kv"] .sld-hit').click();
  await page.locator('.react-flow__node[data-id="bus-mcc"] .sld-hit').click({ position: { x: 15, y: 20 } });

  await page.getByRole("button", { name: /Three-winding/ }).first().click();
  await page.keyboard.press("Control+s");
  await expect(page.getByRole("contentinfo").getByText("Saved", { exact: true })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "Run Load Flow" }).click();
  await expect
    .poll(
      () =>
        page
          .getByRole("complementary", { name: "Project" })
          .getByRole("button", { name: /Load Flow/ })
          .first()
          .innerText(),
      { timeout: 60_000, intervals: [500, 1000, 2000] },
    )
    .not.toContain("not run");

  await page.getByRole("button", { name: "Open editor" }).click();
  const editor = page.getByRole("dialog");
  await editor.waitFor({ timeout: 60_000 });

  await editor.getByRole("tab", { name: "Results" }).click();
  await expect(editor.getByRole("tabpanel", { name: "Results" })).toBeVisible();

  await editor.getByRole("tab", { name: "Tap changer" }).click();
  await editor.locator("#tr3w-f-tap_side").selectOption("lv");
  await editor.locator("#tr3w-f-tap_min").fill("-2");
  await editor.locator("#tr3w-f-tap_max").fill("2");
  await editor.locator("#tr3w-f-tap_neutral").fill("0");
  await editor.locator("#tr3w-f-tap_step_percent").fill("2.5");
  await editor.locator("#tr3w-f-tap_pos").fill("1");

  await expect(editor.locator("#tr3w-f-tap_side")).toHaveValue("lv");
  await expect(editor.locator("#tr3w-f-tap_step_percent")).toHaveValue("2.5");
  await expect(editor.locator("#tr3w-f-tap_pos")).toHaveValue("1");

  const lvVoltage = editor.locator(".fact").filter({ hasText: "LV winding voltage" });
  await expect(lvVoltage).toContainText("0.41");

  await editor.getByRole("tab", { name: "Rating" }).click();
  await editor.locator("#tr3w-f-vector_group").selectOption("YNyn0d11");
  await expect(editor.locator("#tr3w-f-shift_mv_degree")).toHaveValue("0");
  await expect(editor.locator("#tr3w-f-shift_lv_degree")).toHaveValue("330");

  await editor.getByRole("tab", { name: "Impedance and losses" }).click();
  await expect(editor.locator(".tr-pair-table tbody tr")).toHaveCount(3);
  await expect(editor.getByRole("cell", { name: "HV–MV" })).toBeVisible();
  await expect(editor.getByRole("cell", { name: "MV–LV" })).toBeVisible();
  await expect(editor.getByRole("cell", { name: "HV–LV" })).toBeVisible();
});