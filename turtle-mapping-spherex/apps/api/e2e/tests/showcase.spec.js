const { test, expect } = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');

test.use({ video: 'on' });

test('capture desktop and mobile showcase screenshots with a recorded workbench walkthrough', async ({ page }) => {
  const output = path.join(__dirname, '..', 'test-results');
  fs.mkdirSync(output, { recursive: true });

  await page.route('**/api/v1/search?**', async route => route.fulfill({ json: {
    request_id: 'showcase-fixture-request', warnings: [], limitations: [], observations: [{
      observation_id: 'showcase-observation-001', archive_id: 'SHOWCASE-DR1-D1-FIXTURE',
      detector: 'D1', release: 'DR1', wavelength_min_um: 0.75, wavelength_max_um: 1.2,
      observation_time_start: '2026-01-01T00:00:00Z',
      source_url: 'https://example.invalid/illustrative-fixture.fits'
    }]
  }}));
  await page.route('**/api/v1/cutouts', async route => route.fulfill({ json: {
    frames: [{
      observation_id: 'showcase-observation-001', archive_id: 'SHOWCASE-DR1-D1-FIXTURE',
      detector: 'D1', release: 'DR1', observation_time_start: '2026-01-01T00:00:00Z',
      wavelength_min_um: 0.75, wavelength_max_um: 1.2,
      fits_checksum_sha256: 'b'.repeat(64), image_shape: [32, 32],
      preview_url: '/assets/favicon.png', science_warning: 'Illustrative UI fixture only'
    }], failures: [], warnings: []
  }}));
  await page.route('**/api/v1/previews/**', async route => route.fulfill({
    status: 200, contentType: 'image/png',
    body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/8XcAAAAASUVORK5CYII=', 'base64')
  }));

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto('/');
  await page.locator('#ra').fill('180');
  await page.locator('#dec').fill('20');
  await page.getByRole('button', { name: /Find observations/ }).click();
  await expect(page.locator('#observation-list')).toContainText('SHOWCASE-DR1-D1-FIXTURE');
  await page.getByLabel('Select observation SHOWCASE-DR1-D1-FIXTURE').check();
  await page.getByRole('button', { name: /Load selected cutouts/ }).click();
  await expect(page.locator('#frame-image')).toBeVisible();
  await page.screenshot({ path: path.join(output, 'showcase-desktop.png'), fullPage: true });

  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(output, 'showcase-mobile.png'), fullPage: true });
  await expect(page.locator('#search-button')).toBeVisible();
});
test('URL query values remain inert form data rather than executable HTML', async ({ page }) => {
  const payload = '<img src=x onerror="window.__queryXss = true">';
  await page.goto('/?ra=' + encodeURIComponent(payload));
  await expect(page.locator('#ra')).toHaveValue('269.4521');
  expect(await page.locator('img[src="x"]').count()).toBe(0);
  expect(await page.locator('#ra').inputValue()).not.toContain('<');
  expect(await page.evaluate(() => window.__queryXss)).toBeUndefined();
});
