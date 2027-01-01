import { readdirSync, readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

// The docs share one look for controls with legesher.io and the app
// (src/styles/controls.css). These tests check that look: corners, sizes,
// focus, forced colours, more contrast and print. Two things must never come
// back:
//
// - Starlight's default indigo accent. Starlight falls back to it whenever the
//   site sets no accent of its own, so a lost or renamed stylesheet brings it
//   back silently.
// - Pill corners. Starlight's link buttons and menu button are pills and
//   circles by default; the site's controls have 8px corners.

const SCHEMES = ['light', 'dark'] as const;

// The accent, from the brand palette: near-black on light pages, brand cyan and
// light cyan on dark ones. Printing always uses the light values.
const ACCENT = {
  light: {
    '--sl-color-accent': 'rgb(26, 26, 26)',
    '--sl-color-accent-high': 'rgb(26, 26, 26)',
    '--sl-color-accent-low': 'rgb(232, 246, 253)',
    '--sl-color-text-accent': 'rgb(26, 26, 26)',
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

// Light pages use no deep blue-teal: the accent is near-black, and the brand
// cyan is the bar behind the current page and the underline of a text link.
const DEEP_TEAL = 'rgb(11, 115, 150)';

for (const [widthName, viewport] of Object.entries(WIDTHS)) {
  for (const path of PAGES) {
    test(`a light page paints nothing deep blue-teal on ${path} (${widthName})`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await page.emulateMedia({ colorScheme: 'light' });
      await page.goto(path);
      expect(await paintedIn(page, [DEEP_TEAL])).toEqual([]);
    });
  }
}

test('the current page in the light sidebar is a brand cyan bar with dark text', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/api/');
  const current = page.locator(".sidebar-content a[aria-current='page']");
  await expect(current).toHaveCSS('background-color', BRAND_CYAN);
  await expect(current).toHaveCSS('color', 'rgb(26, 26, 26)');
});

for (const [name, media, scheme] of [
  ['a light page', 'screen', 'light'],
  ['a printed dark page', 'print', 'dark'],
] as const) {
  test(`a text link on ${name} is near-black with a cyan underline`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme, media });
    await page.goto('/api/');
    const link = page.locator('.sl-markdown-content p a:not(.not-content a)').first();
    await expect(link).toHaveCSS('color', 'rgb(26, 26, 26)');
    await expect(link).toHaveCSS('text-decoration-line', 'underline');
    await expect(link).toHaveCSS('text-decoration-color', BRAND_CYAN);
    await expect(link).toHaveCSS('font-weight', '600');
  });
}

test('a light text link darkens its underline under the pointer', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/api/');
  const link = page.locator('.sl-markdown-content p a:not(.not-content a)').first();
  await link.hover();
  // The underline takes the link's own colour, which Starlight darkens on hover.
  await expect(link).not.toHaveCSS('text-decoration-color', BRAND_CYAN);
  const ink = await link.evaluate((el) => getComputedStyle(el).color);
  await expect(link).toHaveCSS('text-decoration-color', ink);
});

test('the current sidebar link keeps its cyan bar under the pointer and the keyboard', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/api/');
  const current = page.locator(".sidebar-content a[aria-current='page']");
  await current.hover();
  await expect(current).toHaveCSS('background-color', BRAND_CYAN);
  await page.mouse.move(0, 0);
  await current.focus();
  await expect(current).toHaveCSS('background-color', BRAND_CYAN);
});

test('the onboarding blocks draw their links like the text links', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/onboarding/');
  const links = page.locator(':is(.onb-step-action, .onb-connect-note, .onb-connect-self) a');
  expect(await links.count()).toBeGreaterThan(3);
  for (const link of await links.all()) {
    await expect(link).toHaveCSS('text-decoration-color', BRAND_CYAN);
    await expect(link).toHaveCSS('font-weight', '600');
  }
});

test('the current entry of "On this page" is heavier without moving the list', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/getting-started/');
  const current = page.locator("starlight-toc a[aria-current='true']");
  const heights = await page.locator('starlight-toc a').evaluateAll((links) =>
    links.map((link) => {
      const before = (link as HTMLElement).offsetHeight;
      const was = link.getAttribute('aria-current');
      link.setAttribute('aria-current', 'true');
      const during = (link as HTMLElement).offsetHeight;
      if (was === null) link.removeAttribute('aria-current');
      else link.setAttribute('aria-current', was);
      return during - before;
    }),
  );
  expect(heights.filter((d) => d !== 0)).toEqual([]);
  await expect(current).toHaveCSS('-webkit-text-stroke-width', '0.4px');
});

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
// link buttons and fields, 5px for a checkbox.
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
  ['/onboarding/', '.onb-checklist .lg-check-box', 5],
  ['/api/', '.expressive-code .copy button', 8],
];

for (const [path, selector, radius] of CORNERS) {
  test(`${selector} on ${path} has ${radius}px corners`, async ({ page }) => {
    await page.setViewportSize(WIDTHS.desktop);
    await page.goto(path);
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
// end of the field in both directions, clear of the search icon at the start,
// inside the field, and on a phone clear of the Cancel button beside it.
for (const [widthName, viewport] of Object.entries(WIDTHS)) {
  for (const [path, dir] of [
    ['/getting-started/', 'ltr'],
    ['/ar/getting-started/', 'rtl'],
  ] as const) {
    test(`the search dialog's clear button sits at the end of the field (${dir}, ${widthName})`, async ({ page }) => {
      await page.setViewportSize(viewport);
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
      expect(box.x, 'clear button inside the field').toBeGreaterThanOrEqual(field.x - 0.5);
      expect(box.x + box.width, 'clear button inside the field').toBeLessThanOrEqual(field.x + field.width + 0.5);
      // A tap at the clear button's centre reaches it, not a control on top.
      const hit = await clear.evaluate((el) => {
        const b = el.getBoundingClientRect();
        const at = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
        return at === el || el.contains(at) ? 'clear' : `${at?.tagName.toLowerCase()} ${at?.textContent?.trim().slice(0, 20)}`;
      });
      expect(hit, 'a tap at the clear button reaches it').toBe('clear');
    });
  }
}

// Each home page's hero has one main action; the others are secondary, so
// two cyan buttons never sit side by side. The pages come from the content
// files that declare hero actions.
const CONTENT = new URL('../src/content/docs/', import.meta.url);
const HEROES = readdirSync(CONTENT, { recursive: true })
  .map(String)
  .filter((file) => /\.mdx?$/.test(file))
  .flatMap((file) => {
    const front = readFileSync(new URL(file, CONTENT), 'utf8').match(/^---\n([\s\S]*?)\n---/)?.[1] ?? '';
    const actions = front.match(/^hero:[\s\S]*?^ {2}actions:\n((?: {4}.*\n?)*)/m)?.[1] ?? '';
    const count = (actions.match(/^ {4}- text:/gm) ?? []).length;
    if (!count) return [];
    const slug = file.replace(/\.mdx?$/, '').replace(/(^|\/)index$/, '');
    return [{ path: `/${slug}${slug ? '/' : ''}`, count }];
  });

test('the home pages with hero actions are found', () => {
  expect(HEROES.map((h) => h.path)).toContain('/');
  expect(HEROES.length).toBeGreaterThan(1);
});

for (const { path, count } of HEROES) {
  test(`the hero on ${path} has one main action and the rest secondary`, async ({ page }) => {
    await page.goto(path);
    const kinds = await page
      .locator('.hero .sl-link-button')
      .evaluateAll((els) => els.map((el) => (el.classList.contains('primary') ? 'primary' : el.classList.contains('secondary') ? 'secondary' : [...el.classList].join('.'))));
    expect(kinds.length, `hero actions on ${path}`).toBe(count);
    expect(kinds.filter((k) => k === 'primary'), `main actions on ${path}: ${kinds}`).toHaveLength(1);
    expect(kinds.filter((k) => k !== 'primary' && k !== 'secondary'), `other actions on ${path}: ${kinds}`).toEqual([]);
  });
}

// On a phone the header's controls move into the menu: the account link (the
// only one on a phone) keeps the shared corners, and the theme and language
// selects keep 16px text, below which iOS zooms the page when one takes focus.
test('the account link in the phone menu has 8px corners', async ({ page }) => {
  await page.setViewportSize(WIDTHS.phone);
  await page.goto('/getting-started/');
  await page.locator('.sl-menu-button').click();
  const link = page.locator('.lg-account-slot[data-placement=sidebar] .lg-account:visible');
  await expect(link).toHaveCount(1);
  const corners = await link.evaluate((el) => {
    const cs = getComputedStyle(el);
    return [cs.borderStartStartRadius, cs.borderStartEndRadius, cs.borderEndEndRadius, cs.borderEndStartRadius];
  });
  expect(corners).toEqual(['8px', '8px', '8px', '8px']);
});

test('the theme and language selects keep 16px text on a phone', async ({ page }) => {
  await page.setViewportSize(WIDTHS.phone);
  await page.goto('/getting-started/');
  await page.locator('.sl-menu-button').click();
  const sizes = await page
    .locator('starlight-theme-select select:visible, starlight-lang-select select:visible')
    .evaluateAll((els) => els.map((el) => parseFloat(getComputedStyle(el).fontSize)));
  expect(sizes.length, 'selects in the open menu').toBe(2);
  for (const size of sizes) expect(size).toBeGreaterThanOrEqual(16);
});

// WCAG contrast of two colours, each "rgb(...)" or "rgba(...)" over an opaque base.
const CONTRAST_JS = `
  window.__lgRgb = (c) => c.match(/[\\d.]+/g).map(Number);
  window.__lgOver = (top, base) => { const [r, g, b, a = 1] = top; return [r, g, b].map((v, i) => v * a + base[i] * (1 - a)); };
  window.__lgLum = ([r, g, b]) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  window.__lgContrast = (a, b) => { const [x, y] = [window.__lgLum(a), window.__lgLum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  // The colour an element's background paints, its ancestors' showing through.
  window.__lgPainted = (el) => {
    const probe = document.createElement('i');
    probe.style.color = 'Canvas';
    document.body.append(probe);
    let base = window.__lgRgb(getComputedStyle(probe).color).slice(0, 3);
    probe.remove();
    const layers = [];
    for (let n = el; n; n = n.parentElement) {
      const c = window.__lgRgb(getComputedStyle(n).backgroundColor);
      if ((c[3] ?? 1) === 0) continue;
      layers.push(c);
      if ((c[3] ?? 1) === 1) break;
    }
    for (const layer of layers.reverse()) base = window.__lgOver(layer, base);
    return base;
  };
`;

// Printing uses Starlight's light colours, so every control token takes its
// light value in print, whatever the page's theme. The token names come from
// the light theme's block in the stylesheet.
const LIGHT_TOKENS = [
  ...(readFileSync(new URL('../src/styles/controls.css', import.meta.url), 'utf8')
    .match(/:root\[data-theme='light'\] \{([^}]*)\}/)?.[1]
    .matchAll(/(--[\w-]+):/g) ?? []),
].map((m) => m[1]);

test('the light theme block declares the control tokens', () => {
  expect(LIGHT_TOKENS).toContain('--lg-surface');
  expect(LIGHT_TOKENS.length).toBeGreaterThan(20);
});

const tokens = (page: Page) =>
  page.evaluate((names) => {
    const cs = getComputedStyle(document.documentElement);
    return Object.fromEntries(names.map((n) => [n, cs.getPropertyValue(n).trim()]));
  }, LIGHT_TOKENS);

for (const scheme of SCHEMES) {
  test(`printing gives every control token its light value (${scheme} page)`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: 'light' });
    await page.goto('/getting-started/');
    const light = await tokens(page);
    await page.emulateMedia({ colorScheme: scheme, media: 'print' });
    await page.goto('/getting-started/');
    expect(await tokens(page)).toEqual(light);
  });
}

// The filled main button shows its own focus edge: near-black on light, deep
// cyan on dark. On the dark
// theme that edge is under 3:1 against the cyan face, so there it takes the
// light cyan ring too.
for (const scheme of SCHEMES) {
  test(`keyboard focus on the main button is visible (${scheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme });
    await page.goto('/');
    const main = page.locator('.hero .sl-link-button.primary');
    expect(await main.evaluate((el) => (el.focus(), el.matches(':focus-visible')))).toBe(true);
    const token = (name: string) =>
      page.evaluate((name) => {
        const probe = document.createElement('i');
        probe.style.color = `var(${name})`;
        document.body.append(probe);
        const c = getComputedStyle(probe).color;
        probe.remove();
        return c;
      }, name);
    await expect(main).toHaveCSS('border-top-color', await token('--lg-focus-edge'));
    if (scheme === 'dark') {
      await expect(main).toHaveCSS('outline-style', 'solid');
      await expect(main).toHaveCSS('outline-color', await token('--lg-focus'));
      await expect(main).toHaveCSS('outline-width', '2px');
      await expect(main).toHaveCSS('outline-offset', '2px');
    } else {
      await expect(main).toHaveCSS('outline-color', 'rgba(0, 0, 0, 0)');
    }
  });
}

// Asked for more contrast, the glass fields and chips draw the solid edge,
// 3:1 against the header they sit on.
for (const scheme of SCHEMES) {
  test(`more contrast gives fields the solid 3:1 edge (${scheme})`, async ({ page }) => {
    await page.setViewportSize(WIDTHS.desktop);
    await page.emulateMedia({ colorScheme: scheme, contrast: 'more' });
    await page.goto('/getting-started/');
    await page.addScriptTag({ content: CONTRAST_JS });
    const look = await page.evaluate(() => {
      const w = window as unknown as Record<string, (...a: unknown[]) => number[] & number>;
      const cs = getComputedStyle(document.documentElement);
      const edge = cs.getPropertyValue('--lg-edge').trim();
      const fields = [
        'header starlight-theme-select select',
        'header starlight-lang-select select',
        'site-search button[data-open-modal]',
      ].map((sel) => {
        const el = document.querySelector(sel)!;
        const line = w.__lgRgb(getComputedStyle(el).borderTopColor);
        const under = w.__lgPainted(el.parentElement!);
        return `${sel} ${w.__lgContrast(w.__lgOver(line, under), under).toFixed(2)}`;
      });
      return {
        field: cs.getPropertyValue('--lg-field-line').trim() === edge,
        chip: cs.getPropertyValue('--lg-chip-line').trim() === edge,
        fields,
      };
    });
    expect({ field: look.field, chip: look.chip }).toEqual({ field: true, chip: true });
    for (const f of look.fields) expect(parseFloat(f.split(' ').at(-1)!), f).toBeGreaterThanOrEqual(3);
  });
}

// "On this page" on a phone: open, its edge is already the focus colour, so
// keyboard focus must add the ring.
test('the open "On this page" toggle shows a ring on keyboard focus', async ({ page }) => {
  await page.setViewportSize(WIDTHS.phone);
  await page.goto('/getting-started/');
  const look = await page.evaluate(() => {
    const details = document.querySelector('mobile-starlight-toc details') as HTMLDetailsElement;
    details.open = true;
    const summary = details.querySelector('summary')!;
    const toggle = details.querySelector('.toggle')!;
    const rest = getComputedStyle(toggle).outlineStyle;
    summary.focus();
    return { focusVisible: summary.matches(':focus-visible'), rest, focused: getComputedStyle(toggle).outlineStyle };
  });
  expect(look).toEqual({ focusVisible: true, rest: 'none', focused: 'solid' });
});

// A floating label sits on the edge of its field, over the surface around
// it, so its background is that surface's colour: the page, or a bar's.
for (const scheme of SCHEMES) {
  for (const path of ['/getting-started/', '/playground/']) {
    test(`a floating label on ${path} takes the colour of the surface under it (${scheme})`, async ({ page }) => {
      await page.setViewportSize(WIDTHS.desktop);
      await page.emulateMedia({ colorScheme: scheme });
      await page.goto(path);
      await page.addScriptTag({ content: CONTRAST_JS });
      const labels = await page.locator('.lg-float-label:visible').evaluateAll((els) =>
        els.map((label) => {
          const w = window as unknown as Record<string, (...a: unknown[]) => number[]>;
          const own = w.__lgRgb(getComputedStyle(label).backgroundColor).slice(0, 3).join(',');
          const under = w.__lgPainted(label.closest('.lg-float')!.parentElement!).map(Math.round).join(',');
          return `${label.textContent?.trim()}: ${own} on ${under}`;
        }),
      );
      expect(labels.length, 'floating labels on the page').toBeGreaterThan(0);
      for (const l of labels) {
        const [own, under] = l.split(': ')[1].split(' on ');
        expect(own, l).toBe(under);
      }
    });
  }
}
