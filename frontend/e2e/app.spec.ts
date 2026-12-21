import { expect, test, type Page } from '@playwright/test';

const tracks = ['aaaaaaaaaaa', 'bbbbbbbbbbb', 'ccccccccccc'].map((id, index) => ({
  id, title: ['Bước Qua Mùa Cô Đơn', 'Lạ Lùng', 'Đông Kiếm Em'][index],
  artist: 'Vũ.', duration: 120, artwork: `https://i.ytimg.com/vi/${id}/hqdefault.jpg`,
}));

function wav() {
  const rate = 8000, samples = rate * 4;
  const bytes = Buffer.alloc(44 + samples * 2);
  bytes.write('RIFF', 0); bytes.writeUInt32LE(bytes.length - 8, 4); bytes.write('WAVEfmt ', 8);
  bytes.writeUInt32LE(16, 16); bytes.writeUInt16LE(1, 20); bytes.writeUInt16LE(1, 22);
  bytes.writeUInt32LE(rate, 24); bytes.writeUInt32LE(rate * 2, 28);
  bytes.writeUInt16LE(2, 32); bytes.writeUInt16LE(16, 34); bytes.write('data', 36); bytes.writeUInt32LE(samples * 2, 40);
  for (let i = 0; i < samples; i++) bytes.writeInt16LE(Math.round(Math.sin(i / rate * 440 * 2 * Math.PI) * 200), 44 + i * 2);
  return bytes;
}

async function mockApi(page: Page) {
  await page.route('**/api/session', route => route.fulfill({ json: { authenticated: true, protected: false } }));
  await page.route('**/api/search?*', route => route.fulfill({ json: tracks }));
  await page.route('**/api/tracks/*/prepare', route => route.fulfill({ json: { ready: true } }));
  await page.route('**/api/stream/*', route => route.fulfill({ contentType: 'audio/wav', body: wav() }));
  await page.route('https://i.ytimg.com/**', route => route.fulfill({ contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="400"><rect width="400" height="400" fill="#5c486d"/></svg>' }));
}

test.beforeEach(async ({ page }) => { await mockApi(page); });

test('creates a playlist, searches, saves a favorite and persists after reload', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Hôm nay nghe gì?' })).toBeVisible();
  await page.getByRole('button', { name: 'Tạo mới' }).click();
  await page.getByLabel('Tên playlist').fill('Nhạc về nhà');
  await page.getByRole('dialog').getByRole('button', { name: 'Tạo playlist', exact: true }).click();
  await page.getByRole('navigation', { name: 'Điều hướng chính', exact: true }).getByRole('link', { name: 'Tìm kiếm' }).click();
  await page.getByRole('searchbox').fill('Vũ');
  await page.getByRole('button', { name: 'Tùy chọn Bước Qua Mùa Cô Đơn' }).click();
  await page.getByRole('button', { name: 'Thêm vào yêu thích', exact: true }).click();
  await page.getByRole('button', { name: 'Tùy chọn Bước Qua Mùa Cô Đơn' }).click();
  await page.getByRole('button', { name: 'Thêm vào playlist', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Nhạc về nhà' }).click();
  await page.getByRole('navigation', { name: 'Điều hướng chính', exact: true }).getByRole('link', { name: 'Thư viện' }).click();
  await page.getByRole('button', { name: 'Nhạc về nhà 1 bài hát' }).click();
  await expect(page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Nhạc về nhà' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' })).toBeVisible();
  expect(errors).toEqual([]);
});

test('keeps the same audio element across navigation, seeks and automatically advances', async ({ page }) => {
  await page.goto('/#search');
  await page.getByRole('searchbox').fill('Vũ');
  await page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' }).click();
  await expect.poll(() => page.locator('audio').evaluate((element: HTMLAudioElement) => element.currentSrc.includes('/api/stream/') && !element.paused)).toBe(true);
  await page.locator('audio').evaluate(element => { element.setAttribute('data-owned-test', 'persistent'); });
  await page.getByRole('navigation', { name: 'Điều hướng chính', exact: true }).getByRole('link', { name: 'Trang chủ' }).click();
  await expect(page.locator('audio')).toHaveAttribute('data-owned-test', 'persistent');
  await page.getByRole('button', { name: 'Mở trình phát' }).click();
  await expect(page.getByRole('dialog').getByRole('heading', { name: 'Bước Qua Mùa Cô Đơn' })).toBeVisible();
  await page.getByRole('button', { name: 'Âm lượng', exact: true }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Điều chỉnh bằng nút âm lượng' })).toBeVisible();
  await page.getByRole('slider', { name: 'Tua bài hát' }).fill('2');
  await expect.poll(() => page.locator('audio').evaluate((element: HTMLAudioElement) => element.currentTime)).toBeGreaterThanOrEqual(2);
  await page.locator('audio').evaluate((element: HTMLAudioElement) => { element.currentTime = element.duration - .05; });
  await expect(page.getByRole('dialog').getByRole('heading', { name: 'Lạ Lùng' })).toBeVisible();
  await page.getByRole('button', { name: 'Thu gọn trình phát' }).click();
  await page.getByRole('navigation', { name: 'Điều hướng chính', exact: true }).getByRole('link', { name: 'Thư viện' }).click();
  await expect(page.getByRole('button', { name: 'Mở trình phát' })).toContainText('Lạ Lùng');
});

test('shows retry after source failure and has no horizontal overflow', async ({ page }) => {
  await page.route('**/api/search?*', route => route.fulfill({ status: 502, json: { error: { message: 'Nguồn đang bận.' } } }));
  await page.goto('/#search');
  await page.getByRole('searchbox').fill('Vũ');
  await expect(page.getByText('Nguồn đang bận.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Thử lại' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test('home screen mode polls preparation before loading audio and publishes media metadata', async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(navigator, 'standalone', { value: true }));
  let polls = 0;
  let streamRequests = 0;
  await page.route('**/api/tracks/*/prepare', route => route.fulfill({ status: 202, json: { ready: false } }));
  await page.route('**/api/tracks/*/status', route => { polls++; return route.fulfill({ json: { ready: polls >= 2 } }); });
  page.on('request', request => { if (request.url().includes('/api/stream/')) streamRequests++; });
  await page.goto('/#search');
  await expect(page.getByRole('button', { name: 'Thêm Mây vào màn hình chính' })).toHaveCount(0);
  await page.getByRole('searchbox').fill('Vũ');
  await page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' }).click();
  await expect(page.getByRole('button', { name: 'Mở trình phát' })).toContainText('Đang lấy bài nhạc');
  expect(streamRequests).toBe(0);
  await expect.poll(() => page.locator('audio').evaluate((element: HTMLAudioElement) => element.currentSrc.includes('/api/stream/') && !element.paused), { timeout: 10000 }).toBe(true);
  expect(polls).toBeGreaterThanOrEqual(2);
  await expect.poll(() => page.evaluate(() => navigator.mediaSession.metadata?.title)).toBe('Bước Qua Mùa Cô Đơn');
  expect(await page.evaluate(() => navigator.mediaSession.playbackState)).toBe('playing');
});

test('a user tap can resume a prepared song when autoplay is rejected', async ({ page }) => {
  await page.addInitScript(() => {
    const play = HTMLMediaElement.prototype.play;
    let rejected = false;
    HTMLMediaElement.prototype.play = function () {
      if (this.getAttribute('src')?.includes('/api/stream/') && !rejected) {
        rejected = true;
        return Promise.reject(new DOMException('User gesture required', 'NotAllowedError'));
      }
      return play.call(this);
    };
  });
  await page.goto('/#search');
  await page.getByRole('searchbox').fill('Vũ');
  await page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' }).click();
  await page.getByRole('button', { name: 'Mở trình phát' }).click();
  await expect(page.getByRole('alert')).toContainText('Bài đã sẵn sàng');
  await page.getByRole('dialog').getByRole('button', { name: 'Phát', exact: true }).click();
  await expect.poll(() => page.locator('audio').evaluate((element: HTMLAudioElement) => !element.paused && element.currentTime > 0)).toBe(true);
  await expect(page.getByRole('alert')).toHaveCount(0);
});

test('preparation failure remains visible and the activation clip cannot advance the queue', async ({ page }) => {
  await page.route('**/api/tracks/*/prepare', route => route.fulfill({ status: 502, json: { error: { message: 'Nguồn tạm bận, thử lại nhé.' } } }));
  await page.goto('/#search');
  await page.getByRole('searchbox').fill('Vũ');
  await page.getByRole('button', { name: 'Phát Bước Qua Mùa Cô Đơn' }).click();
  await page.getByRole('button', { name: 'Mở trình phát' }).click();
  await expect(page.getByRole('alert')).toContainText('Nguồn tạm bận');
  // Let the 50 ms activation clip finish: its events must not clear the error or select another song.
  await page.waitForTimeout(250);
  await expect(page.getByRole('alert')).toContainText('Nguồn tạm bận');
  await expect(page.getByRole('dialog').getByRole('heading', { name: 'Bước Qua Mùa Cô Đơn' })).toBeVisible();
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Phát', exact: true })).toBeVisible();
});
