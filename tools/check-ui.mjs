import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const require = createRequire(new URL('../frontend/package.json', import.meta.url));
const { chromium } = require('@playwright/test');
const root = fileURLToPath(new URL('..', import.meta.url));
const output = path.join(root, 'docs/images');
await fs.mkdir(output, { recursive: true });
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--mute-audio'] });
try {
  // Rasterize the project's own vector icon for iOS Home Screen support.
  const iconPage = await browser.newPage();
  const svg = await fs.readFile(path.join(root, 'frontend/public/icon.svg'), 'utf8');
  const png = await iconPage.evaluate(async svg => {
    const image = new Image();
    image.src = `data:image/svg+xml,${encodeURIComponent(svg)}`;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 180;
    canvas.getContext('2d').drawImage(image, 0, 0, 180, 180);
    return canvas.toDataURL('image/png').split(',')[1];
  }, svg);
  await fs.writeFile(path.join(root, 'frontend/public/apple-touch-icon.png'), Buffer.from(png, 'base64'));
  await iconPage.close();
  const page = await browser.newPage({ viewport: { width: 393, height: 852 }, deviceScaleFactor: 1 });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('http://127.0.0.1:8000');
  await page.getByRole('heading', { name: 'Hôm nay nghe gì?' }).waitFor();
  await page.screenshot({ path: path.join(output, 'home-mobile.png'), fullPage: true });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.screenshot({ path: path.join(output, 'home-desktop.png'), fullPage: true });
  await page.setViewportSize({ width: 393, height: 852 });
  await page.goto('http://127.0.0.1:8000/#search');
  await page.getByRole('searchbox').fill('Vu Buoc Qua Mua Co Don');
  const first = page.locator('.track-row__main').first();
  await first.waitFor({ timeout: 60000 });
  await page.screenshot({ path: path.join(output, 'search-mobile.png'), fullPage: true });
  await first.click();
  await page.waitForFunction(() => {
    const audio = document.querySelector('audio');
    return audio && !audio.paused && audio.currentTime > .1;
  }, undefined, { timeout: 210000 });
  await page.getByRole('button', { name: 'Mở trình phát' }).click();
  await page.getByRole('dialog').waitFor();
  await page.screenshot({ path: path.join(output, 'player-mobile.png'), fullPage: true });
  console.log(JSON.stringify({
    realPlayback: await page.locator('audio').evaluate(audio => ({ playing: !audio.paused, duration: audio.duration, position: audio.currentTime })),
    horizontalOverflow: await page.evaluate(() => document.documentElement.scrollWidth > innerWidth),
    errors,
  }));
} finally { await browser.close(); }
