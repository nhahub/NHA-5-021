import { expect } from '@playwright/test';
import { enterDestination, preview, test } from './helpers/navigation.js';
import { preferenceKey } from '../src/features/accessibility/preferences.js';

test('shared links expose the NVIP preview without JavaScript', async ({ browser, baseURL }) => {
  const page = await browser.newPage({ javaScriptEnabled: false, baseURL });
  try {
    for (const route of ['/', '/methodology', '/earth/gallery']) {
      await page.goto(route);
      const image = 'https://ai-in-space.azurewebsites.net/imagery/nvip-saturn.jpg';
      await expect(page.locator('meta[property="og:image"]')).toHaveAttribute('content', image);
      await expect(page.locator('meta[name="twitter:image"]')).toHaveAttribute('content', image);
      await expect(page.locator('meta[name="twitter:card"]')).toHaveAttribute('content', 'summary_large_image');
    }
    const size = await page.evaluate(async () => {
      const img = new Image();
      img.src = new URL(document.querySelector('meta[property="og:image"]').content).pathname;
      await img.decode();
      return [img.naturalWidth, img.naturalHeight];
    });
    expect(size).toEqual([1200, 630]);
  } finally {
    await page.close();
  }
});

test('public search metadata describes NVIP and its square PNG icon', async ({ page }) => {
  const home = 'https://ai-in-space.azurewebsites.net/';
  await page.goto('/');
  await expect(page).toHaveTitle(/NVIP .* Space Website/);
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', home);
  const schema = page.locator('script[type="application/ld+json"]');
  await expect(schema).toHaveCount(1);
  expect(JSON.parse(await schema.textContent())).toMatchObject({ '@type': 'WebSite', name: 'NVIP', url: home });
  const icon = page.locator('link[rel="icon"][type="image/png"]');
  await expect(icon).toHaveAttribute('sizes', '192x192');
  const png = await page.request.get(await icon.getAttribute('href'));
  expect(png.headers()['content-type']).toContain('image/png');
  const data = await png.body();
  expect([data.readUInt32BE(16), data.readUInt32BE(20)]).toEqual([192, 192]);
  await page.goto('/methodology');
  await expect(page.locator('link[rel="canonical"]')).toHaveAttribute('href', home + 'methodology');
  await expect(schema).toHaveCount(0);
  await page.goto('/login');
  await expect(page).toHaveTitle('Sign in | NVIP');
  await expect(page.locator('link[rel="canonical"]')).toHaveCount(0);
});

test('the NVIP logo is shared across lockups and the favicon serves at small sizes', async ({ page }) => {
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true })), preferenceKey);
  await page.goto('/');
  const compact = page.getByRole('banner').getByRole('link', { name: 'NVIP home', exact: true });
  await expect(compact).toBeVisible();
  const compactMark = compact.locator('.brand-mark');
  await expect(compactMark).toBeVisible();
  await expect(compact.getByRole('img', { name: 'NVIP home' })).toBeVisible();
  const monogram = await compactMark.locator('.brand-monogram').getAttribute('d');
  expect(monogram).toBeTruthy();

  const favicon = await page.locator('link[rel="icon"][type="image/svg+xml"]').getAttribute('href');
  const asset = await page.request.get(favicon);
  expect(asset.ok()).toBe(true);
  expect(asset.headers()['content-type']).toContain('image/svg+xml');
  const rendered = await page.evaluate(async (url) => {
    const icon = new Image(16, 16);
    icon.src = url;
    await icon.decode();
    return icon.naturalWidth === icon.naturalHeight && icon.naturalWidth > 0;
  }, favicon);
  expect(rendered).toBe(true);

  await page.goto('/login');
  const primary = page.getByRole('banner').getByRole('link', { name: 'NVIP — NASA Visual Intelligence Platform home' });
  await expect(primary).toBeVisible();
  await expect(primary.locator('.brand-mark')).toBeVisible();
  await expect(primary.locator('.brand-monogram')).toHaveAttribute('d', monogram);
  await expect(primary.getByText('NASA Visual Intelligence Platform')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeEnabled();
});

test('contextual navigation keeps a distinct active state and credit links stay underlined', async ({ page }) => {
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true })), preferenceKey);
  await page.goto('/');
  const activeStyle = (link) => link.evaluate((node) => {
    const style = getComputedStyle(node);
    return { line: style.textDecorationLine, indicator: style.boxShadow };
  });
  const card = page.locator('#destination-exoplanets');
  await expect(card.getByRole('link', { name: 'Exoplanet Explorer' })).toHaveCSS('text-decoration-line', 'none');
  await expect(card.locator('.image-credit')).toHaveCSS('text-decoration-line', 'none');
  const researchImage = page.locator('#destination-research');
  await researchImage.getByRole('button', { name: /Image information and credits/ }).press('Enter');
  await expect(researchImage.getByRole('link', { name: /G\. Mahler/ })).toHaveCSS('text-decoration-line', 'underline');
  await page.keyboard.press('Escape');
  const entry = page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'About' });
  await entry.press('Enter');
  await expect(entry).toHaveAttribute('aria-current', 'page');
  expect(await activeStyle(entry)).toMatchObject({ line: 'none', indicator: expect.stringContaining('inset') });

  await preview(page);
  await enterDestination(page, 'Exoplanet Explorer');
  const discovery = page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Exoplanet Catalog', exact: true });
  await expect(discovery).toHaveAttribute('aria-current', 'page');
  expect(await activeStyle(discovery)).toMatchObject({ line: 'none', indicator: expect.stringContaining('inset') });
  await expect(page.locator('#main-content')).toBeFocused();
  await discovery.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(discovery).toBeFocused();
  await expect(discovery).toHaveCSS('outline-style', 'solid');
});

test('both landing role paths use their own primary accent and open the correct registration choice', async ({ page }) => {
  await page.emulateMedia({colorScheme:'dark'});
  await page.goto('/#accounts');
  const section = page.getByRole('region', { name: 'Find your place in the universe.' });
  await expect(section.getByRole('heading', { name: 'Find your place in the universe.' })).toBeVisible();
  const centers = await section.locator('.section-heading h2, .section-heading p, .landing-account-note')
    .evaluateAll((nodes) => nodes.map((node) => {
      const rect = node.getBoundingClientRect();
      return { align: getComputedStyle(node).textAlign, midpoint: rect.left + rect.width / 2 };
    }));
  expect(centers).toHaveLength(3);
  for (const item of centers) {
    expect(item.align).toBe('center');
    expect(item.midpoint).toBeCloseTo(centers[0].midpoint, 0);
  }
  const paths = [
    ['Begin exploring', 'Student', 'rgb(169, 215, 250)'],
    ['Begin investigating', 'Researcher', 'rgb(212, 193, 250)'],
  ];
  for (const [label, role, color] of paths) {
    await section.getByRole('button', { name: `Learn more about the ${role} role` }).click();
    const button = section.getByRole('link', { name: label, exact: true });
    await expect(button).toHaveCSS('background-color', color);
    await button.click();
    await expect(page.getByRole('radio', { name: role, exact: true })).toBeChecked();
    await page.goto('/#accounts');
  }
});

for (const scheme of ['light', 'dark']) {
  test(`approved logo and compact source controls work in ${scheme}`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    if (scheme === 'light') await page.setViewportSize({ width: 390, height: 850 });
    await preview(page);
    await page.goto('/#destinations');
    const logo = page.getByRole('banner').getByRole('link', { name: 'NVIP home', exact: true }).locator('.brand');
    await expect(logo).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
    await expect(logo).toHaveCSS('box-shadow', 'none');
    await expect(logo).toHaveCSS('border-top-width', '0px');
    const foreground = await logo.evaluate(node => getComputedStyle(node).color);
    await expect(logo.locator('.brand-mark')).toBeVisible();
    await expect(logo.locator('.brand-monogram')).toHaveCSS('stroke', foreground);
    const hero = page.locator('.landing-hero-credit');
    await expect(hero.getByRole('link')).toHaveCount(0);
    await expect(hero.getByRole('button')).toHaveCount(1);
    await hero.getByRole('button').press('Enter');
    await expect(hero.getByRole('link', { name: scheme === 'light' ? /Goddard/ : /Cornell/ })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(hero.getByRole('link')).toHaveCount(0);
    for (const key of ['earth', 'exoplanets']) {
      const portal = page.locator('#destination-' + key);
      await expect(portal.getByRole('link')).toHaveCount(1);
      await expect(portal.locator('.image-credit')).toHaveText('Procedural 3D globe · NVIP WebGL Visualizer');
    }
    for (const key of ['research', 'analytics']) {
      const portal = page.locator('#destination-' + key);
      await expect(portal.getByRole('link')).toHaveCount(1);
      await expect(portal.getByRole('button', { name: /Image information and credits/ })).toHaveCount(1);
    }
    const card = page.locator('#destination-research');
    const opener = card.getByRole('button', { name: /Image information and credits/ });
    const credit = card.getByRole('link', { name: /G\. Mahler/ });
    await expect(credit).toBeHidden();
    await opener.press('Enter');
    await expect(credit).toBeVisible();
    await expect(credit).toHaveAttribute('href', 'https://esawebb.org/images/potm2503a/');
    await page.keyboard.press('Tab');
    await expect(credit).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(credit).toBeHidden();
    const source = 'https://esawebb.org/images/potm2503a/';
    await page.route(source, (route) => route.fulfill({ contentType: 'text/html', body: '<h1>Referenced observation</h1>' }));
    await opener.press('Enter');
    await credit.click();
    await expect(page).toHaveURL(source);
    await page.goBack();
    await page.locator('#destination-earth').getByRole('link', { name: 'Earth Observation' }).click();
    await expect(page).toHaveURL('/earth/gallery');
  });
}
