import { expect, test, type Page } from '@playwright/test';

// The docs share one look for controls with legesher.io and the app
// (src/styles/controls.css). Two things must never come back:
//
// - Starlight's default indigo accent. Starlight falls back to it whenever the
//   site sets no accent of its own, so a lost or renamed stylesheet brings it
//   back silently.
// - Pill corners. Starlight's link buttons and menu button are pills and
//   circles by default; the site's controls have 8px corners.

const SCHEMES = ['light', 'dark'] as const;

// The accent, from the brand palette: deep cyan on light pages, brand cyan and
// light cyan on dark ones. Printing always uses the light values.
const ACCENT = {
  light: {
    '--sl-color-accent': 'rgb(11, 115, 150)',
    '--sl-color-accent-high': 'rgb(11, 115, 150)',
    '--sl-color-accent-low': 'rgb(232, 246, 253)',
    '--sl-color-text-accent': 'rgb(11, 115, 150)',
  },
  dark: {
    '--sl-color-accent': 'rgb(108, 197, 224)',
    '--sl-color-accent-high': 'rgb(144, 215, 235)',
    '--sl-color-accent-low': 'rgba(108, 197, 224, 0.16)',
    '--sl-color-text-accent': 'rgb(144, 215, 235)',
  },
} as const;

// Starlight's own default accent colours, dark then light, as its props.css
// declares them. None of them may be painted anywhere.
const STARLIGHT_DEFAULTS = [
  'hsl(224, 54%, 20%)',
  'hsl(224, 100%, 60%)',
  'hsl(224, 100%, 85%)',
  'hsl(234, 88%, 90%)',
  'hsl(234, 90%, 60%)',
  'hsl(234, 80%, 30%)',
];

const BRAND_CYAN = 'rgb(108, 197, 224)';

const PAGES = [
  '/',
  '/ar/',
  '/getting-started/',
  '/ar/getting-started/',
  '/onboarding/',
  '/playground/',
  '/api/',
  '/api/reference/operations/redeem_device_code/',
];

const WIDTHS = { desktop: { width: 1280, height: 900 }, phone: { width: 390, height: 844 } } as const;

/** Each accent variable as the colour it resolves to, read through a probe element. */
const accentNow = (page: Page) =>
  page.evaluate((names) => {
    const probe = document.createElement('i');
    document.body.append(probe);
    const out: Record<string, string> = {};
    for (const name of names) {
      probe.style.color = `var(${name})`;
      out[name] = getComputedStyle(probe).color;
    }
    probe.remove();
    return out;
  }, Object.keys(ACCENT.light));

/** Every element (and ::before/::after) painted in one of `banned`, by property. */
const paintedIn = (page: Page, banned: string[]) =>
  page.evaluate((banned) => {
    const probe = document.createElement('i');
    document.body.append(probe);
    const rgb = banned.map((c) => {
      probe.style.color = c;
      return getComputedStyle(probe).color;
    });
    probe.remove();
    const PROPS = [
      'color',
      'background-color',
      'border-top-color',
      'border-right-color',
      'border-bottom-color',
      'border-left-color',
      'outline-color',
      'text-decoration-color',
      'accent-color',
      'fill',
      'stroke',
      'box-shadow',
    ];
    const hits: string[] = [];
    const name = (el: Element) =>
      el.tagName.toLowerCase() + (el.id ? `#${el.id}` : '') + (el.classList.length ? `.${[...el.classList].join('.')}` : '');
    for (const el of document.querySelectorAll('body *')) {
      for (const pseudo of [null, '::before', '::after']) {
        const cs = getComputedStyle(el, pseudo);
        if (pseudo && cs.content === 'none') continue;
        for (const prop of PROPS) {
          const value = cs.getPropertyValue(prop);
          const hit = rgb.find((c) => value.includes(c));
          if (hit) hits.push(`${name(el)}${pseudo ?? ''} ${prop}: ${hit}`);
        }
      }
    }
    return [...new Set(hits)];
  }, banned);

/**
 * Every visible control on the page with its corner radius and size. Hidden
 * and fully transparent ones (a native select under a custom face) are skipped.
 */
const controls = (page: Page) =>
  page.evaluate(() => {
    const SELECTOR = [
      'button',
      'select',
      'input:not([type=checkbox], [type=radio], [type=hidden])',
      'a.sl-link-button',
      '.lg-btn',
      '.lg-chip',
      '.lg-seg',
      '.lg-check-box',
      '[role=button]',
      'mobile-starlight-toc .toggle',
    ].join(',');
    const name = (el: Element) =>
      el.tagName.toLowerCase() + (el.id ? `#${el.id}` : '') + (el.classList.length ? `.${[...el.classList].join('.')}` : '');
    return [...document.querySelectorAll(SELECTOR)]
      .filter((el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))
      .map((el) => {
        const cs = getComputedStyle(el);
        const box = el.getBoundingClientRect();
        const corners = [
          cs.borderTopLeftRadius,
          cs.borderTopRightRadius,
          cs.borderBottomRightRadius,
          cs.borderBottomLeftRadius,
        ].map((r) => parseFloat(r));
        return { name: name(el), radius: Math.max(...corners), width: box.width, height: box.height };
      })
      .filter((c) => c.width > 0 && c.height > 0);
  });

for (const scheme of SCHEMES) {
  test(`the accent is the brand palette, not Starlight's default (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto('/getting-started/');
    await expect(page.locator('html')).toHaveAttribute('data-theme', scheme);
    expect(await accentNow(page)).toEqual(ACCENT[scheme]);
  });

  test(`printing keeps the light brand accent (${scheme} page)`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme, media: 'print' });
    await page.goto('/getting-started/');
    expect(await accentNow(page)).toEqual(ACCENT.light);
  });

  test(`the main buttons are brand cyan with dark text (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto('/');
    const main = page.locator('.hero .sl-link-button.primary');
    await expect(main).toHaveCount(1);
    await expect(main).toHaveCSS('background-color', BRAND_CYAN);
    const ink = await main.evaluate((el) => getComputedStyle(el).color.match(/\d+/g)!.slice(0, 3).map(Number));
    expect(Math.max(...ink), `dark text on the main button (${ink})`).toBeLessThan(40);
  });

  for (const [widthName, viewport] of Object.entries(WIDTHS)) {
    for (const path of PAGES) {
      test(`nothing is painted in Starlight's default accent on ${path} (${scheme}, ${widthName})`, async ({ page }) => {
        await page.setViewportSize(viewport);
        await page.emulateMedia({ colorScheme: scheme });
        await page.goto(path);
        expect(await paintedIn(page, STARLIGHT_DEFAULTS)).toEqual([]);
      });
    }
  }
}

for (const [widthName, viewport] of Object.entries(WIDTHS)) {
  for (const path of PAGES) {
    test(`no control on ${path} is a pill or a circle (${widthName})`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await page.goto(path);
      const found = await controls(page);
      expect(found.length, 'controls found on the page').toBeGreaterThan(0);
      const pills = found
        .filter((c) => c.radius >= Math.min(c.width, c.height) / 2 - 0.5)
        .map((c) => `${c.name} radius ${c.radius}px on ${Math.round(c.width)}x${Math.round(c.height)}`);
      expect(pills).toEqual([]);
    });
  }
}

// The controls the site styles carry the shared corners: 8px for buttons,
// link buttons, fields, chips and segmented controls, 4px for a segment
// inside one, 5px for a checkbox.
const CORNERS: [string, string, number][] = [
  ['/', '.hero .sl-link-button', 8],
  ['/', 'header .lg-account:visible', 8],
  ['/', 'site-search button[data-open-modal]', 8],
  ['/', 'header starlight-theme-select select', 8],
  ['/', 'header starlight-lang-select select', 8],
  ['/getting-started/', '.lg-code select.lg-snippet-lang', 8],
  ['/getting-started/', '.lg-code .lg-code-copy', 8],
  ['/playground/', '#pg-root .lg-btn', 8],
  ['/playground/', '#pg-root select.lg-field', 8],
  ['/onboarding/', '#onb-connect-btn', 8],
  ['/onboarding/', '.onb-agent-list .lg-chip', 8],
  ['/onboarding/', '#pg-root .lg-seg', 8],
  ['/onboarding/', '#pg-root .lg-seg button:visible', 4],
  ['/onboarding/', '.onb-checklist .lg-check-box', 5],
  ['/onboarding/', '#pg-root .pg-tabs [role=tab]', 4],
  ['/api/', '.expressive-code .copy button', 8],
];

for (const [path, selector, radius] of CORNERS) {
  test(`${selector} on ${path} has ${radius}px corners`, async ({ page }) => {
    await page.setViewportSize(WIDTHS.desktop);
    await page.goto(path);
    if (path === '/onboarding/' && selector.includes('lg-chip')) await page.locator('#onb-connect-btn').click();
    const all = page.locator(selector);
    expect(await all.count(), `${selector} is on the page`).toBeGreaterThan(0);
    const radii = await all.evaluateAll((els) =>
      els.map((el) => {
        const cs = getComputedStyle(el);
        return [cs.borderStartStartRadius, cs.borderStartEndRadius, cs.borderEndEndRadius, cs.borderEndStartRadius]
          .map((r) => parseFloat(r))
          .filter((r) => r > 0);
      }),
    );
    // A segment joined to its neighbour has square corners on that side; every
    // rounded corner is the shared radius.
    for (const corners of radii) {
      expect(corners.length, `${selector} has rounded corners`).toBeGreaterThan(0);
      for (const r of corners) expect(r).toBe(radius);
    }
  });
}

// Expressive Code's copy button is drawn in layers: the button, its face in a
// div, its edge in ::before. It is the small icon-only secondary button: 36px
// square, the secondary face and edge, both opaque. (Chrome reports a 1.5px
// edge as 1px, so the edge is checked by its colour, not its width.)
for (const scheme of SCHEMES) {
  test(`the code copy button is the small secondary icon button (${scheme})`, async ({ page }) => {
    await page.setViewportSize(WIDTHS.desktop);
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto('/api/');
    const button = page.locator('.expressive-code .copy button').first();
    await expect(button).toHaveCount(1);
    const look = await button.evaluate((el) => {
      const probe = document.createElement('i');
      document.body.append(probe);
      const token = (name: string) => {
        probe.style.color = `var(${name})`;
        return getComputedStyle(probe).color;
      };
      const edge = getComputedStyle(el, '::before');
      const face = getComputedStyle(el.querySelector('div')!);
      const look = {
        size: `${el.offsetWidth}x${el.offsetHeight}`,
        edge: edge.borderTopColor === token('--lg-sec-edge') && edge.opacity === '1',
        face: face.backgroundColor === token('--lg-sec') && face.opacity === '1',
      };
      probe.remove();
      return look;
    });
    expect(look).toEqual({ size: '36x36', edge: true, face: true });
  });
}

// The playground's file tabs are pieces of the editor at the small height.
test('the playground file tabs are 36px tall', async ({ page }) => {
  await page.setViewportSize(WIDTHS.desktop);
  await page.goto('/onboarding/');
  const tabs = page.locator('#pg-root .pg-tabs [role=tab]');
  expect(await tabs.count()).toBeGreaterThan(1);
  const heights = await tabs.evaluateAll((els) => els.map((el) => el.offsetHeight));
  for (const height of heights) expect(height).toBe(36);
});

test('the menu button on a phone is a rounded square, not a circle', async ({ page }) => {
  await page.setViewportSize(WIDTHS.phone);
  await page.goto('/getting-started/');
  const button = page.locator('.sl-menu-button');
  await expect(button).toBeVisible();
  await expect(button).toHaveCSS('border-top-left-radius', '8px');
});

test('the search field in the search dialog has the shared corners', async ({ page }) => {
  await page.setViewportSize(WIDTHS.desktop);
  await page.goto('/getting-started/');
  await page.locator('site-search button[data-open-modal]').click();
  const input = page.locator('#starlight__search .pagefind-ui__search-input');
  await expect(input).toBeVisible();
  await expect(input).toHaveCSS('border-top-left-radius', '8px');
});

// Pagefind places the clear button with a physical right. It belongs at the
// end of the field in both directions, clear of the search icon at the start.
for (const [path, dir] of [
  ['/getting-started/', 'ltr'],
  ['/ar/getting-started/', 'rtl'],
] as const) {
  test(`the search dialog's clear button sits at the end of the field (${dir})`, async ({ page }) => {
    await page.setViewportSize(WIDTHS.desktop);
    await page.goto(path);
    await page.locator('site-search button[data-open-modal]').click();
    const input = page.locator('#starlight__search .pagefind-ui__search-input');
    await input.fill('pack');
    const clear = page.locator('#starlight__search .pagefind-ui__search-clear');
    await expect(clear).toBeVisible();
    const field = (await input.boundingBox())!;
    const box = (await clear.boundingBox())!;
    const middle = field.x + field.width / 2;
    if (dir === 'ltr') expect(box.x, 'clear button in the end half of the field').toBeGreaterThan(middle);
    else expect(box.x + box.width, 'clear button in the end half of the field').toBeLessThan(middle);
  });
}
