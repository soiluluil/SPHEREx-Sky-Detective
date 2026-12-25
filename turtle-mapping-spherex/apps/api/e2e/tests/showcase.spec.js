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

test('all deep-link query fields treat markup payloads as inert input', async ({ page }) => {
  const payload = '<img src=x onerror="window.__queryXss = true">';
  const query = new URLSearchParams({
    ra: payload, dec: payload, start: payload, end: payload,
    radius: payload, detector: payload
  });
  await page.goto('/?' + query.toString());
  await expect(page.locator('#ra')).toHaveValue('269.4521');
  await expect(page.locator('#dec')).toHaveValue('4.6934');
  await expect(page.locator('#start')).toHaveValue('');
  await expect(page.locator('#end')).toHaveValue('');
  await expect(page.locator('#radius')).toHaveValue('0.05');
  await expect(page.locator('#detector')).toHaveValue('');
  expect(await page.locator('img[src="x"]').count()).toBe(0);
  expect(await page.evaluate(() => window.__queryXss)).toBeUndefined();
});

test('admin sign-in accepts a one-time MFA recovery code format', async ({ page }) => {
  await page.goto('/superadmin');
  await expect(page.locator('#login-totp')).toHaveAttribute('pattern', '[A-Fa-f0-9 -]{6,40}');
  await expect(page.locator('#mfa-recovery-display')).toHaveCount(1);
  await expect(page.locator('#mfa-recovery-copy')).toHaveText('Copy recovery codes');
});

test('basic accessibility semantics for labels, names, images and landmarks', async ({ page }) => {
  await page.goto('/');
  const unlabeledControls = await page.locator('input:not([type="hidden"]), select, textarea').evaluateAll(elements =>
    elements.filter(element =>
      !element.labels?.length &&
      !element.getAttribute('aria-label') &&
      !element.getAttribute('aria-labelledby')
    ).map(element => element.outerHTML.slice(0, 180))
  );
  const unnamedButtons = await page.locator('button').evaluateAll(elements =>
    elements.filter(element =>
      !element.getAttribute('aria-label') &&
      !element.getAttribute('aria-labelledby') &&
      !element.innerText.trim()
    ).map(element => element.outerHTML.slice(0, 180))
  );
  const imagesWithoutAlt = await page.locator('img:not([alt])').count();
  expect(unlabeledControls, 'every form control should have a programmatic label').toEqual([]);
  expect(unnamedButtons, 'every button should have an accessible name').toEqual([]);
  expect(imagesWithoutAlt, 'every image should declare alt text (empty is allowed for decorative images)').toBe(0);
  await expect(page.locator('main')).toHaveCount(1);
  await expect(page.locator('h1')).toHaveCount(1);
});


test('keyboard-only navigation reaches primary search controls and activates search', async ({ page }) => {
  let searchRequests = 0;
  await page.route('**/api/v1/search?**', async route => {
    searchRequests += 1;
    await route.fulfill({ json: {
      request_id: 'keyboard-navigation-fixture', warnings: [], limitations: [], observations: []
    }});
  });
  await page.goto('/');
  await page.keyboard.press('Tab');
  const first = await page.evaluate(() => ({
    tag: document.activeElement?.tagName,
    id: document.activeElement?.id,
    name: document.activeElement?.getAttribute('aria-label') || document.activeElement?.innerText?.trim()
  }));
  expect(first.tag).not.toBe('BODY');
  await page.locator('#ra').focus();
  await page.keyboard.press('Tab');
  await expect(page.locator('#dec')).toBeFocused();
  await page.locator('#search-button').focus();
  await expect(page.locator('#search-button')).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => searchRequests).toBe(1);
  await expect(page.locator('#observation-list')).toContainText('No observations match these filters');
});

test('mobile viewport does not introduce document-level horizontal overflow', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto('/');
  const dimensions = await page.evaluate(() => {
    const viewport = document.documentElement.clientWidth;
    const offenders = [...document.querySelectorAll('body *')].map(element => {
      const rect = element.getBoundingClientRect();
      return {
        tag: element.tagName.toLowerCase(),
        id: element.id,
        className: typeof element.className === 'string' ? element.className : '',
        left: Math.round(rect.left),
        right: Math.round(rect.right),
        width: Math.round(rect.width)
      };
    }).filter(item => item.width > 0 && item.right > viewport + 1)
      .sort((a, b) => b.right - a.right).slice(0, 12);
    return { viewport, document: document.documentElement.scrollWidth, offenders };
  });
  expect(
    dimensions.document,
    `Horizontal overflow at mobile width: ${JSON.stringify(dimensions.offenders)}`
  ).toBeLessThanOrEqual(dimensions.viewport + 1);
});


test('axe WCAG 2.1 A/AA audit has no automated violations on the public workbench', async ({ page }) => {
  await page.goto('/');
  await page.addScriptTag({ url: 'https://cdn.jsdelivr.net/npm/axe-core@4.10.3/axe.min.js' });
  const results = await page.evaluate(async () => window.axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] }
  }));
  const violations = results.violations.map(item => ({
    id: item.id,
    impact: item.impact,
    description: item.description,
    nodes: item.nodes.map(node => ({
      target: node.target,
      summary: node.failureSummary
    }))
  }));
  expect(violations, JSON.stringify(violations, null, 2)).toEqual([]);
});
