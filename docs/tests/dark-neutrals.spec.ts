import { expect, test, type Page } from '@playwright/test';

// Dark mode on the docs uses the brand's neutral greys (src/styles/custom.css),
// the same steps legesher.io and the app use. Starlight's own dark greys are
// tinted blue (hue 224), its "blue" is a navy, Expressive Code's focus edge and
// selection colours are navies from its Night Owl theme, and a lost or
// reordered stylesheet brings them back silently. Light and print keep the
// frameworks' colours: the override must never reach them.

// Each variable the dark block sets, with the colour it must resolve to.
const DARK = {
  '--sl-color-gray-1': 'rgb(246, 246, 246)',
  '--sl-color-gray-2': 'rgb(208, 208, 208)',
  '--sl-color-gray-3': 'rgb(163, 163, 163)',
  '--sl-color-gray-4': 'rgb(74, 74, 74)',
  '--sl-color-gray-5': 'rgb(46, 46, 46)',
  '--sl-color-gray-6': 'rgb(30, 30, 30)',
  '--sl-color-black': 'rgb(20, 20, 20)',
  '--sl-color-bg': 'rgb(20, 20, 20)',
  '--sl-color-bg-nav': 'rgb(30, 30, 30)',
  '--sl-color-bg-sidebar': 'rgb(30, 30, 30)',
  '--sl-color-bg-inline-code': 'rgb(46, 46, 46)',
  '--sl-color-blue-low': 'rgb(46, 46, 46)',
  '--sl-color-blue': 'rgb(108, 197, 224)',
  '--sl-color-blue-high': 'rgb(144, 215, 235)',
  '--sl-color-backdrop-overlay': 'rgba(20, 20, 20, 0.66)',
  '--ec-focusBrd': 'rgb(108, 197, 224)',
  '--ec-codeSelBg': 'rgb(46, 46, 46)',
  '--ec-uiSelBg': 'rgb(46, 46, 46)',
  '--lg-code-bg': 'rgb(30, 30, 30)',
  '--lg-code-selection': 'rgb(46, 46, 46)',
  '--lg-code-bracket': 'rgb(46, 46, 46)',
  '--lg-code-bracket-edge': 'rgb(115, 115, 115)',
  '--lg-code-active-line': 'rgb(38, 38, 38)',
} as const;

// The same Starlight variables as its props.css declares them for light. Print
// uses these too, whatever theme the page is in.
const STARLIGHT_LIGHT = {
  '--sl-color-gray-1': 'hsl(224, 14%, 16%)',
  '--sl-color-gray-2': 'hsl(224, 10%, 23%)',
  '--sl-color-gray-3': 'hsl(224, 7%, 36%)',
  '--sl-color-gray-4': 'hsl(224, 6%, 56%)',
  '--sl-color-gray-5': 'hsl(224, 6%, 77%)',
  '--sl-color-gray-6': 'hsl(224, 20%, 94%)',
  '--sl-color-black': 'hsl(0, 0%, 100%)',
  '--sl-color-bg': 'hsl(0, 0%, 100%)',
  '--sl-color-bg-nav': 'hsl(224, 19%, 97%)',
  '--sl-color-bg-sidebar': 'hsl(0, 0%, 100%)',
  '--sl-color-bg-inline-code': 'hsl(224, 20%, 94%)',
  '--sl-color-blue-low': 'hsl(234, 88%, 90%)',
  '--sl-color-blue': 'hsl(234, 90%, 60%)',
  '--sl-color-blue-high': 'hsl(234, 80%, 30%)',
  '--sl-color-backdrop-overlay': 'hsla(225, 9%, 36%, 0.66)',
} as const;

// The three the dark block sets that are Expressive Code's own. Its names are
// generated, so the tests below also read what its stylesheet declares.
const EXPRESSIVE_CODE = ['--ec-focusBrd', '--ec-codeSelBg', '--ec-uiSelBg'] as const;

const PAGES = [
  '/',
  '/ar/',
  '/why-legesher/',
  '/getting-started/',
  '/ar/getting-started/',
  '/onboarding/',
  '/playground/',
  '/api/',
  '/api/errors-and-limits/',
  '/api/reference/operations/redeem_device_code/',
  '/reference/supported-languages/',
  '/reference/language-packs/python-ar/',
];

const WIDTHS = { desktop: { width: 1280, height: 900 }, phone: { width: 390, height: 844 } } as const;

/** Each variable as the colour it resolves to, and each expected value as the browser writes it. */
const resolved = (page: Page, expected: Record<string, string>) =>
  page.evaluate((expected) => {
    const probe = document.createElement('i');
    document.body.append(probe);
    const now: Record<string, string> = {};
    const want: Record<string, string> = {};
    for (const [name, value] of Object.entries(expected)) {
      probe.style.color = `var(${name})`;
      now[name] = getComputedStyle(probe).color;
      probe.style.color = value;
      want[name] = getComputedStyle(probe).color;
    }
    probe.remove();
    return { now, want };
  }, expected);

/**
 * What the frameworks' own stylesheets give the page for each variable, as a
 * colour, or null when none of them declares it. Starlight and Expressive Code
 * ship every rule in a cascade layer and the docs' stylesheets are unlayered,
 * so the layered rules are the frameworks' alone: of those that match the
 * page, the last one read is the value the page would have without the docs.
 */
const fromTheFrameworks = (page: Page, names: readonly string[]) =>
  page.evaluate((names) => {
    const found: Record<string, string | null> = Object.fromEntries(names.map((name) => [name, null]));
    const walk = (rules: CSSRuleList, layered: boolean) => {
      for (const rule of rules) {
        if (rule instanceof CSSMediaRule && !matchMedia(rule.conditionText).matches) continue;
        if (layered && rule instanceof CSSStyleRule && rule.selectorText.includes(':root') && document.documentElement.matches(rule.selectorText))
          for (const name of names) found[name] = rule.style.getPropertyValue(name).trim() || found[name];
        if ('cssRules' in rule) walk(rule.cssRules as CSSRuleList, layered || rule instanceof CSSLayerBlockRule);
      }
    };
    for (const sheet of document.styleSheets) walk(sheet.cssRules, false);
    const probe = document.createElement('i');
    document.body.append(probe);
    for (const name of names) {
      if (found[name] === null) continue;
      probe.style.color = found[name];
      found[name] = getComputedStyle(probe).color;
    }
    probe.remove();
    return found;
  }, names);

/** A code block that scrolls sideways, which Expressive Code makes a Tab stop, with keyboard focus on it. */
const focusedCodeBlock = async (page: Page) => {
  await page.setViewportSize(WIDTHS.phone);
  await page.goto('/getting-started/');
  const block = page.locator('.expressive-code pre[tabindex="0"]').first();
  await expect(block).toBeVisible();
  expect(await block.evaluate((el: HTMLElement) => (el.focus(), el.matches(':focus-visible')))).toBe(true);
  await expect(block).not.toHaveCSS('outline-style', 'none');
  return block;
};

/** Starlight's note aside, as its Markdown renders one. No page has one yet, so the test adds it. */
const addNote = (page: Page) =>
  page.locator('.sl-markdown-content > p').first().evaluate((first) => {
    first.insertAdjacentHTML(
      'afterend',
      `<aside aria-label="Note" class="starlight-aside starlight-aside--note">
        <p class="starlight-aside__title" aria-hidden="true">Note</p>
        <div class="starlight-aside__content"><p>Text with <a href="/getting-started/">a link</a>.</p></div>
      </aside>`,
    );
  });

/** Contrast of two colours the browser wrote as rgb(), per WCAG. */
const contrast = (a: string, b: string) => {
  const luminance = (colour: string) => {
    const [r, g, b] = (colour.match(/[\d.]+/g) ?? []).slice(0, 3).map((v) => {
      const c = Number(v) / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
};

/**
 * Every surface painted in a blue or navy: a background, a drawn border or
 * outline, or a shadow whose hue is between 205 and 265 degrees with any
 * saturation worth the name. The brand cyan and its washes sit near 194
 * degrees and pass. Text colours (the syntax palette has blues) are not
 * surfaces and are not read, and neither is a line drawn in the element's own
 * text colour, such as the editor's caret.
 */
const blueSurfaces = (page: Page) =>
  page.evaluate(() => {
    const blue = (r: number, g: number, b: number) => {
      const max = Math.max(r, g, b);
      const min = Math.min(r, g, b);
      if (max - min < 4) return false;
      const light = (max + min) / 510;
      const sat = (max - min) / 255 / (1 - Math.abs(2 * light - 1));
      if (sat < 0.04) return false;
      let hue = max === r ? ((g - b) / (max - min)) % 6 : max === g ? (b - r) / (max - min) + 2 : (r - g) / (max - min) + 4;
      hue = (hue * 60 + 360) % 360;
      return hue >= 205 && hue <= 265;
    };
    const colours = (value: string) =>
      [...value.matchAll(/rgba?\(([^)]+)\)/g)]
        .map((m) => m[1].split(/[\s,/]+/).filter(Boolean).map(Number))
        .filter(([, , , a = 1]) => a > 0);
    const name = (el: Element) =>
      el.tagName.toLowerCase() + (el.id ? `#${el.id}` : '') + (el.classList.length ? `.${[...el.classList].join('.')}` : '');
    const hits: string[] = [];
    const read = (el: Element, pseudo: string | null) => {
      const cs = getComputedStyle(el, pseudo);
      if (pseudo && cs.content === 'none' && pseudo !== '::backdrop') return;
      const surfaces: [string, string][] = [['background-color', cs.backgroundColor], ['background-image', cs.backgroundImage]];
      const ink = (value: string) => value === cs.color;
      for (const side of ['top', 'right', 'bottom', 'left']) {
        const colour = cs.getPropertyValue(`border-${side}-color`);
        if (cs.getPropertyValue(`border-${side}-style`) !== 'none' && parseFloat(cs.getPropertyValue(`border-${side}-width`)) > 0 && !ink(colour))
          surfaces.push([`border-${side}-color`, colour]);
      }
      if (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0 && !ink(cs.outlineColor)) surfaces.push(['outline-color', cs.outlineColor]);
      if (cs.boxShadow !== 'none') surfaces.push(['box-shadow', cs.boxShadow]);
      for (const [prop, value] of surfaces)
        for (const [r, g, b] of colours(value)) if (blue(r, g, b)) hits.push(`${name(el)}${pseudo ?? ''} ${prop}: rgb(${r}, ${g}, ${b})`);
    };
    for (const el of document.querySelectorAll('html, body, body *')) {
      for (const pseudo of [null, '::before', '::after']) read(el, pseudo);
      if (el.tagName === 'DIALOG') read(el, '::backdrop');
    }
    return [...new Set(hits)];
  });

test('the dark greys are the neutral steps of the brand palette', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/getting-started/');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  expect((await resolved(page, DARK)).now).toEqual(DARK);
});

test('light keeps the greys Starlight gives it', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/getting-started/');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  const { now, want } = await resolved(page, STARLIGHT_LIGHT);
  expect(now).toEqual(want);
  const code = Object.fromEntries(EXPRESSIVE_CODE.map((name) => [name, `var(${name})`]));
  expect((await resolved(page, code)).now).toEqual(await fromTheFrameworks(page, EXPRESSIVE_CODE));
});

for (const scheme of ['light', 'dark'] as const) {
  test(`printing keeps the light greys (${scheme} page)`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: scheme, media: 'print' });
    await page.goto('/getting-started/');
    const { now, want } = await resolved(page, STARLIGHT_LIGHT);
    expect(now).toEqual(want);
    const code = Object.fromEntries(EXPRESSIVE_CODE.map((name) => [name, `var(${name})`]));
    expect((await resolved(page, code)).now).toEqual(await fromTheFrameworks(page, EXPRESSIVE_CODE));
  });
}

test('the code block colours set in dark are ones Expressive Code declares', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/getting-started/');
  const theirs = await fromTheFrameworks(page, EXPRESSIVE_CODE);
  for (const name of EXPRESSIVE_CODE) expect(theirs[name], name).not.toBeNull();
});

test('a code block reached with the keyboard has the cyan focus edge in dark', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  const block = await focusedCodeBlock(page);
  await expect(block).toHaveCSS('outline-color', DARK['--ec-focusBrd']);
  const ground = await block.evaluate((el) => getComputedStyle(el).backgroundColor);
  expect(ground).toBe(DARK['--sl-color-gray-6']);
  expect(contrast(DARK['--ec-focusBrd'], ground)).toBeGreaterThanOrEqual(3);
  expect(contrast(DARK['--ec-focusBrd'], DARK['--sl-color-bg'])).toBeGreaterThanOrEqual(3);
});

test('a code block reached with the keyboard keeps its own focus edge in light', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  const block = await focusedCodeBlock(page);
  const theirs = await fromTheFrameworks(page, EXPRESSIVE_CODE);
  await expect(block).toHaveCSS('outline-color', theirs['--ec-focusBrd'] as string);
  expect(theirs['--ec-focusBrd']).not.toBe(DARK['--ec-focusBrd']);
});

test('a note in dark is the plain grey with the cyan edge and title', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/why-legesher/');
  await addNote(page);
  const note = page.locator('.starlight-aside--note');
  await expect(note).toHaveCSS('background-color', DARK['--sl-color-blue-low']);
  await expect(note).toHaveCSS('border-inline-start-color', DARK['--sl-color-blue']);
  await expect(note.locator('.starlight-aside__title')).toHaveCSS('color', DARK['--sl-color-blue-high']);
  await expect(note.locator('a')).toHaveCSS('color', DARK['--sl-color-blue-high']);
  expect(contrast(DARK['--sl-color-blue-high'], DARK['--sl-color-blue-low'])).toBeGreaterThanOrEqual(4.5);
  expect(contrast(DARK['--sl-color-blue'], DARK['--sl-color-bg'])).toBeGreaterThanOrEqual(3);
  expect(await blueSurfaces(page)).toEqual([]);
});

for (const [widthName, viewport] of Object.entries(WIDTHS)) {
  for (const path of PAGES) {
    test(`no surface on ${path} is blue or navy in dark (${widthName})`, async ({ page }) => {
      await page.setViewportSize(viewport);
      await page.emulateMedia({ colorScheme: 'dark' });
      await page.goto(path);
      await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
      expect(await blueSurfaces(page)).toEqual([]);
    });
  }

  test(`the open search is neutral in dark (${widthName})`, async ({ page }) => {
    await page.setViewportSize(viewport);
    await page.emulateMedia({ colorScheme: 'dark' });
    await page.goto('/why-legesher/');
    await page.locator('button[data-open-modal]').first().click();
    const dialog = page.locator('dialog[open]');
    await expect(dialog).toBeVisible();
    await dialog.locator('input').first().fill('language');
    await expect(dialog.locator('.pagefind-ui__result').first()).toBeVisible();
    expect(await blueSurfaces(page)).toEqual([]);
    const backdrop = await dialog.evaluate((el) => getComputedStyle(el, '::backdrop').backgroundColor);
    expect(backdrop).toBe(DARK['--sl-color-backdrop-overlay']);
  });
}
