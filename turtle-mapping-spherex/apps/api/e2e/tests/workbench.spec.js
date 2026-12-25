const { test, expect } = require('@playwright/test');

test('search, select an observation, and load its image frame', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => route.fulfill({ json: {
    request_id: 'browser-test-request', warnings: [], limitations: [], observations: [{
      observation_id: 'obs-001', archive_id: 'DR1-D1-test-frame', detector: 'D1', release: 'DR1',
      wavelength_min_um: 0.75, wavelength_max_um: 1.2, observation_time_start: '2026-01-01T00:00:00Z',
      source_url: 'https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/test.fits'
    }]
  }}));
  await page.route('**/api/v1/cutouts', async route => route.fulfill({ json: {
    frames: [{ observation_id: 'obs-001', archive_id: 'DR1-D1-test-frame', detector: 'D1', release: 'DR1',
      observation_time_start: '2026-01-01T00:00:00Z', wavelength_min_um: 0.75, wavelength_max_um: 1.2,
      fits_checksum_sha256: 'a'.repeat(64), image_shape: [32, 32], preview_url: '/assets/favicon.png',
      science_warning: 'Fixture preview' }], failures: [], warnings: []
  }}));
  await page.route('**/api/v1/previews/**', async route => route.fulfill({
    status: 200, contentType: 'image/png',
    body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/8XcAAAAASUVORK5CYII=', 'base64')
  }));
  await page.route('**/api/v1/jobs/detect', async route => route.fulfill({ json: { status_url: '/api/v1/jobs/detect-fixture', queue: 'test' } }));
  await page.route('**/api/v1/jobs/detect-fixture', async route => route.fulfill({ json: { status: 'complete', result: {
    threshold_sigma: 5, detections: [{ ra: 180, dec: 20, snr: 8, astrometric_error_arcsec: 0.3 }]
  } }}));
  await page.route('**/api/v1/catalog/gaia?**', async route => route.fulfill({ json: { count: 1, source: 'Gaia DR3', note: 'fixture', rows: [
    { id: 'gaia-fixture', label: 'Gaia fixture', ra: 180, dec: 20, epoch_propagated: true, position_error_ra_mas: 1, position_error_dec_mas: 1 }
  ] }}));
  await page.route('**/api/v1/project', async route => route.fulfill({ json: { projection: 'TAN', image_shape: [32, 32], positions: [
    { id: 'gaia-fixture', catalog: 'gaia', label: 'Gaia fixture', ra: 180, dec: 20, x: 16, y: 16, epoch_propagated: true }
  ] }}));
  await page.route('**/api/v1/crossmatch', async route => route.fulfill({ json: { matches: [
    { detection_index: 0, catalog_id: 'gaia-fixture', catalog_label: 'GAIA Gaia fixture', separation_arcsec: 0, accepted_tolerance_arcsec: 2 }
  ] }}));
  await page.goto('/');
  await page.locator('#ra').fill('180');
  await page.locator('#dec').fill('20');
  await page.getByRole('button', { name: /Find observations/ }).click();
  await expect(page.locator('#observation-list')).toContainText('DR1-D1-test-frame');
  await page.getByLabel('Select observation DR1-D1-test-frame').check();
  await page.getByRole('button', { name: /Load selected cutouts/ }).click();
  await expect(page.locator('#frame-image')).toBeVisible();
  await expect(page.locator('#frame-image')).toHaveJSProperty('naturalWidth', 1);
  await expect(page.locator('#frame-index')).toContainText('FRAME 01 / 01');
  await expect(page.locator('#frame-image')).toHaveAttribute('src', /a{64}-asinh-050-100\.png/);
  await expect(page.locator('#detect')).toBeEnabled();
  await expect(page.locator('#stack')).toBeDisabled();
  await expect(page.locator('#science-help')).toContainText('Stack/difference require compatible WCS');
  await page.getByRole('button', { name: 'Detect sources' }).click();
  await expect(page.locator('#science-results')).toContainText('1 detections');
  await page.locator('[data-catalog="gaia"]').check();
  await expect(page.locator('#science-results')).toContainText('1 one-to-one positional matches');
  await expect(page.locator('#catalog-markers .catalog-mark.matched')).toHaveCount(1);
});

test('invalid coordinate ranges are rejected before a network search', async ({ page }) => {
  await page.goto('/');
  await page.locator('#ra').fill('400');
  await expect.poll(() => page.locator('#ra').evaluate(el => el.validity.rangeOverflow)).toBe(true);
  await expect(page.locator('#space-scene')).toHaveAttribute('data-render-engine', 'threejs-webgl');
});

test('NASA sample shortcut preserves a real FITS retrieval failure', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => route.fulfill({ json: {
    request_id: 'nasa-sample-test', warnings: [], limitations: [], observations: [{
      observation_id: 'spherex-dr1-tutorial-d2', archive_id: '2025W19_1B_0166_1',
      detector: 'D2', release: 'DR1', source_url: 'https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/example.fits'
    }]
  }}));
  await page.route('**/api/v1/cutouts', async route => route.fulfill({ json: {
    frames: [], failures: [{ archive_id: '2025W19_1B_0166_1', reason: 'fixture: upstream FITS unavailable' }], warnings: []
  }}));
  await page.goto('/?sample=spherex-dr1-d2');
  await expect(page.locator('#notice')).toContainText('NASA FITS retrieval failed');
  await expect(page.locator('#notice')).toContainText('upstream FITS unavailable');
  await expect(page.locator('#notice')).not.toContainText('observation loaded');
});

test('NASA sample shortcut reports partial retrieval instead of success', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => route.fulfill({ json: {
    request_id: 'nasa-sample-partial-test', warnings: [], limitations: [], observations: [{
      observation_id: 'spherex-dr1-tutorial-d2', archive_id: '2025W19_1B_0166_1',
      detector: 'D2', release: 'DR1', source_url: 'https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/example.fits'
    }]
  }}));
  await page.route('**/api/v1/cutouts', async route => route.fulfill({ json: {
    frames: [{ observation_id: 'spherex-dr1-tutorial-d2', archive_id: '2025W19_1B_0166_1',
      detector: 'D2', release: 'DR1', preview_url: '/assets/favicon.png', image_shape: [1, 1] }],
    failures: [{ archive_id: 'another-frame', reason: 'fixture: second frame unavailable' }], warnings: []
  }}));
  await page.goto('/?sample=spherex-dr1-d2');
  await expect(page.locator('#notice')).toContainText('Partial FITS retrieval');
  await expect(page.locator('#notice')).not.toContainText('NASA SPHEREx DR1 tutorial observation loaded');
});


test('empty archive results render a useful empty state without enabling cutout loading', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => route.fulfill({ json: {
    request_id: 'empty-search-request', warnings: ['No public observations cover this position.'], limitations: [],
    observations: []
  }}));
  await page.goto('/');
  await page.getByRole('button', { name: /Find observations/ }).click();
  await expect(page.locator('#observation-list')).toContainText('No observations match these filters');
  await expect(page.locator('#result-count')).toHaveText('0 RESULTS');
  await expect(page.locator('#load-selected')).toBeDisabled();
  await expect(page.locator('#notice')).toContainText('No public observations cover this position');
});

test('archive HTTP errors are surfaced and the search control recovers', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => route.fulfill({
    status: 502, json: { detail: 'IRSA search failed. Check the archive connection and retry.' }
  }));
  await page.goto('/');
  await page.getByRole('button', { name: /Find observations/ }).click();
  await expect(page.locator('#notice')).toContainText('IRSA search failed');
  await expect(page.locator('#service-label')).toHaveText('Archive search unavailable');
  await expect(page.locator('#search-button')).toBeEnabled();
  await expect(page.locator('#search-button')).toContainText('Find observations');
});

test('invalid wavelength bounds are rejected by the API and shown without losing the form', async ({ page }) => {
  await page.route('**/api/v1/search?**', async route => {
    const requestUrl = new URL(route.request().url());
    expect(Number(requestUrl.searchParams.get('wavelength_min_um'))).toBe(5);
    expect(Number(requestUrl.searchParams.get('wavelength_max_um'))).toBe(2);
    await route.fulfill({ status: 422, json: { detail: 'Minimum wavelength must be lower than maximum wavelength.' } });
  });
  await page.goto('/');
  await page.locator('#wave-min').fill('5');
  await page.locator('#wave-max').fill('2');
  await page.getByRole('button', { name: /Find observations/ }).click();
  await expect(page.locator('#notice')).toContainText('Minimum wavelength must be lower');
  await expect(page.locator('#wave-min')).toHaveValue('5');
  await expect(page.locator('#wave-max')).toHaveValue('2');
  await expect(page.locator('#search-button')).toBeEnabled();
});
