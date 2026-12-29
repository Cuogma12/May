import { expect, test, type Page } from "@playwright/test";

async function drawOwnFighter(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Bút vẽ", exact: true }).click();
  await page.locator("#drawing-canvas").scrollIntoViewIfNeeded();
  const rect = (await page.locator("#drawing-canvas").boundingBox())!;
  const points = [
    [0.44, 0.27],
    [0.57, 0.29],
    [0.62, 0.42],
    [0.57, 0.61],
    [0.43, 0.6],
    [0.37, 0.44],
    [0.44, 0.27],
  ];
  await page.mouse.move(
    rect.x + rect.width * points[0][0],
    rect.y + rect.height * points[0][1],
  );
  await page.mouse.down();
  for (const [x, y] of points.slice(1))
    await page.mouse.move(rect.x + rect.width * x, rect.y + rect.height * y, {
      steps: 5,
    });
  await page.mouse.up();
}

test("drawing, undo, roster persistence, export and safe user text", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Vẽ xấu. Đánh đau." }),
  ).toBeVisible();
  await expect(page.locator("#drawing-canvas")).toHaveAttribute(
    "data-empty",
    "true",
  );
  await expect(
    page.getByRole("button", { name: "Hoàn tác", exact: true }),
  ).toBeDisabled();
  await page.screenshot({ path: ".cache/studio-preview.png", fullPage: true });
  const canvas = page.locator("#drawing-canvas");
  await page.getByRole("button", { name: "Màu cam", exact: true }).click();
  await canvas.scrollIntoViewIfNeeded();
  const rect = (await canvas.boundingBox())!;
  await page.mouse.move(rect.x + rect.width * 0.55, rect.y + rect.height * 0.3);
  await page.mouse.down();
  await page.mouse.move(rect.x + rect.width * 0.7, rect.y + rect.height * 0.4, {
    steps: 10,
  });
  await page.mouse.up();
  await expect(
    page.getByRole("button", { name: "Làm lại nét vẽ", exact: true }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Hoàn tác", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Làm lại nét vẽ", exact: true }),
  ).toBeEnabled();
  await page
    .getByRole("button", { name: "Làm lại nét vẽ", exact: true })
    .click();
  await page.locator("#fighter-name").fill("<img src=x onerror=alert(1)>");
  await page.getByRole("button", { name: "Lưu quái", exact: true }).click();
  await page.getByRole("button", { name: "Bộ sưu tập", exact: true }).click();
  await expect(page.locator(".saved-card h2")).toHaveText(
    "<img src=x onerror=alert(1)>",
  );
  await expect(page.locator(".saved-card img")).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "Bộ sưu tập", exact: true }).click();
  await expect(page.locator(".saved-card")).toHaveCount(1);
  const download = page.waitForEvent("download");
  await page.locator("[data-export]").click();
  expect((await download).suggestedFilename()).toMatch(/\.png$/);
  await page.getByRole("button", { name: "Chọn quái", exact: true }).click();
  await expect(page.locator("#fighter-name")).toHaveValue(
    "<img src=x onerror=alert(1)>",
  );
  await page.getByRole("button", { name: "Xóa bản vẽ", exact: true }).click();
  await page
    .getByRole("button", { name: "LÊN SÀN THÔI!", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("cần có nét vẽ");
  expect(errors).toEqual([]);
});

test("playable duel loads, pauses, takes damage, rematches and cleans up", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await drawOwnFighter(page);
  await page
    .getByRole("button", { name: "LÊN SÀN THÔI!", exact: true })
    .click();
  await expect(page.locator("#arena-canvas")).toHaveAttribute(
    "data-ready",
    "true",
    { timeout: 20_000 },
  );
  await expect(page.locator("#arena-canvas canvas")).toBeVisible();
  await page.screenshot({ path: ".cache/arena-preview.png", fullPage: true });
  await page.getByRole("button", { name: "Tạm dừng", exact: true }).click();
  const paused = await page.locator("#clock").textContent();
  await page.waitForTimeout(1200);
  await expect(page.locator("#clock")).toHaveText(paused!);
  await page.getByRole("button", { name: "Chiến tiếp", exact: true }).click();
  await expect
    .poll(async () => page.locator("#hp-value-0").textContent(), {
      timeout: 18_000,
    })
    .not.toBe("100 / 100");
  await page.getByRole("button", { name: "Tạm dừng", exact: true }).click();
  await page
    .getByRole("button", { name: "Chơi lại từ đầu", exact: true })
    .click();
  await expect(page.locator("#arena-canvas")).toHaveAttribute(
    "data-ready",
    "true",
  );
  await expect(page.locator("#hp-value-0")).toHaveText("100 / 100");
  await page.getByRole("button", { name: "Về xưởng vẽ", exact: true }).click();
  await expect(page.locator("#drawing-canvas")).toBeVisible();
  expect(errors).toEqual([]);
});

test("two players can move and attack using the same keyboard", async ({
  page,
}) => {
  await page.goto("/");
  await drawOwnFighter(page);
  await page.getByRole("button", { name: "2 người", exact: true }).click();
  await page.locator('[data-player="1"]').click();
  await expect(page.locator("#drawing-canvas")).toHaveAttribute(
    "data-empty",
    "true",
  );
  await drawOwnFighter(page);
  await page
    .getByRole("button", { name: "LÊN SÀN THÔI!", exact: true })
    .click();
  await expect(page.locator("#arena-canvas")).toHaveAttribute(
    "data-ready",
    "true",
  );
  await expect(page.locator("#clock")).not.toHaveText("60", { timeout: 8000 });
  await page.keyboard.down("d");
  await page.keyboard.down("ArrowLeft");
  await page.keyboard.down("f");
  await page.keyboard.down("l");
  await expect
    .poll(() => page.locator("#hp-value-0").textContent(), { timeout: 8000 })
    .not.toBe("100 / 100");
  await expect
    .poll(() => page.locator("#hp-value-1").textContent(), { timeout: 8000 })
    .not.toBe("100 / 100");
  await page.keyboard.up("d");
  await page.keyboard.up("ArrowLeft");
  await page.keyboard.up("f");
  await page.keyboard.up("l");
});

test("own drawing animates in preview and samples stay optional", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("#motion-preview")).toHaveAttribute(
    "data-empty",
    "true",
  );
  await drawOwnFighter(page);
  await expect(page.locator("#motion-preview")).toHaveAttribute(
    "data-empty",
    "false",
  );
  const image = await page
    .locator("#motion-preview")
    .evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL());
  await expect
    .poll(() =>
      page
        .locator("#motion-preview")
        .evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL()),
    )
    .not.toBe(image);
  for (const motion of ["walk", "jump", "attack"]) {
    await page.locator(`[data-motion="${motion}"]`).click();
    await expect(page.locator("#motion-preview")).toHaveAttribute(
      "data-motion",
      motion,
    );
  }
  await page.screenshot({
    path: ".cache/own-drawing-animation.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Xóa bản vẽ", exact: true }).click();
  await expect(page.locator("#motion-preview")).toHaveAttribute(
    "data-empty",
    "true",
  );
  await page.getByRole("button", { name: "Dùng mẫu", exact: true }).click();
  await expect(page.locator("#drawing-canvas")).toHaveAttribute(
    "data-empty",
    "false",
  );
  await page.getByRole("button", { name: "2 người", exact: true }).click();
  await page.locator('[data-player="1"]').click();
  await expect(page.locator("#drawing-canvas")).toHaveAttribute(
    "data-empty",
    "true",
  );
  await drawOwnFighter(page);
  await page.getByRole("button", { name: "Đấu máy", exact: true }).click();
  await page.getByRole("button", { name: "2 người", exact: true }).click();
  await expect(page.locator("#drawing-canvas")).toHaveAttribute(
    "data-empty",
    "false",
  );
});

test("mobile layout fits and supports drawing and touch controls", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({ path: ".cache/mobile-preview.png", fullPage: true });
  await page.getByRole("button", { name: "Thêm mắt", exact: true }).click();
  const box = (await page.locator("#drawing-canvas").boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.6, box.y + box.height * 0.4);
  await page
    .getByRole("button", { name: "LÊN SÀN THÔI!", exact: true })
    .click();
  await expect(page.locator("#arena-canvas")).toHaveAttribute(
    "data-ready",
    "true",
  );
  await expect(
    page.getByRole("button", { name: "Đi trái", exact: true }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
