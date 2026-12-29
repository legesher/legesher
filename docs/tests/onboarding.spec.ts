import { readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

import {
  AGENT_PROMPT,
  AGENT_SETUP_URL,
  SETUP_WAYS,
  CHECKLIST_STEPS,
  CHECKLIST_STORAGE_KEY,
} from '../src/onboarding/steps';

// The onboarding page: "What will you build now?", Onboard with an agent, and
// the Onboarding Checklist.
// Everything the assertions compare against is read from the artifacts the
// site itself reads (docs/generated/) or from the published documents the
// page's steps come from.

type LangMeta = { code: string; native: string; name: string; rtl: boolean };
const generated = (path: string) =>
  JSON.parse(readFileSync(new URL(`../generated/${path}`, import.meta.url), 'utf8'));
const VENDORED = new Set(
  Object.keys(
    JSON.parse(readFileSync(new URL('../public/wheels/wheels-manifest.json', import.meta.url), 'utf8')).packs,
  ),
);
const OFFERED = (generated('snippet-langs.json') as LangMeta[]).filter((l) => VENDORED.has(l.code));
const RTL_LANG = OFFERED.find((l) => l.rtl)!;

const repoFile = (path: string) => readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8');

async function openOnboarding(page: Page, url = '/onboarding/') {
  await page.goto(url);
  // The page's script has run once the progress line is live.
  await expect(page.locator('.onb-progress-text')).toHaveAttribute('aria-live', 'polite');
}

test.describe('the page', () => {
  test('is reachable and opens on the mark, the heading and Onboard with an agent', async ({ page }) => {
    await openOnboarding(page);
    const h1 = page.locator('h1');
    await expect(h1).toHaveCount(1);
    await expect(h1).toHaveText('What will you build now?');
    const mark = page.locator('.onb-mark img');
    await expect(mark).toBeVisible();
    const markBox = (await mark.boundingBox())!;
    const h1Box = (await h1.boundingBox())!;
    expect(markBox.y + markBox.height).toBeLessThanOrEqual(h1Box.y + 1);
    const connect = page.getByRole('button', { name: 'Onboard with an agent' });
    await expect(connect).toBeVisible();
    expect((await connect.boundingBox())!.y).toBeGreaterThan(h1Box.y);
    await expect(page.getByRole('heading', { name: 'Onboarding Checklist' })).toBeVisible();
    // Top to bottom: heading, button, checklist. The playground has its own page.
    const connectBox = (await page.locator('.onb-connect').boundingBox())!;
    const checklistBox = (await page.locator('.onb-checklist').boundingBox())!;
    expect(checklistBox.y).toBeGreaterThan(connectBox.y + connectBox.height - 1);
    await expect(page.locator('#pg-root')).toHaveCount(0);
  });

  test('is listed in the sidebar as Onboarding, right after Quick Start', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/onboarding/');
    const links = await page.locator('nav.sidebar a').allTextContents();
    const labels = links.map((t) => t.trim());
    const quickStart = labels.indexOf('Quick Start');
    expect(quickStart).toBeGreaterThanOrEqual(0);
    expect(labels[quickStart + 1]).toBe('Onboarding');
    await expect(page.locator('nav.sidebar a[aria-current="page"]')).toHaveText('Onboarding');
  });

  test('Spanish and Arabic readers get the English page through the docs fallback', async ({ page }) => {
    for (const [prefix, dir] of [
      ['es', 'ltr'],
      ['ar', 'rtl'],
    ] as const) {
      await openOnboarding(page, `/${prefix}/onboarding/`);
      await expect(page.locator('html')).toHaveAttribute('lang', prefix);
      await expect(page.locator('html')).toHaveAttribute('dir', dir);
      await expect(page.locator('h1')).toHaveText('What will you build now?');
      await expect(page.locator('main')).toHaveAttribute('lang', 'en');
      await expect(page.getByRole('heading', { name: 'Onboarding Checklist' })).toBeVisible();
      // The link under the button finds the steps here too.
      await page.getByRole('link', { name: 'Or walk through the steps yourself' }).click();
      const target = new URL(page.url()).hash;
      expect(target).not.toBe('');
      await expect(page.locator(target)).toHaveCount(1);
      await expect(page.locator('.onb-checklist').locator(target)).toHaveCount(1);
    }
  });

  test('the Arabic page lays its frame out right to left', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await openOnboarding(page, '/ar/onboarding/');
    // Starlight's chrome follows the locale: the sidebar moves to the right.
    const sidebar = (await page.locator('.sidebar-pane').boundingBox())!;
    const main = (await page.locator('main').boundingBox())!;
    expect(sidebar.x).toBeGreaterThanOrEqual(main.x + main.width - 1);
  });
});

test.describe('the prompt for a coding agent', () => {
  const connectButton = (page: Page) => page.locator('#onb-connect-btn');

  test('one press on Onboard with an agent copies exactly the prompt and says so, and nothing opens', async ({ page, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    await openOnboarding(page);
    const button = connectButton(page);
    await expect(button).toHaveAccessibleName('Onboard with an agent');
    await expect(button).toHaveRole('button');
    const before = { button: (await button.boundingBox())!, checklist: (await page.locator('.onb-checklist').boundingBox())! };
    await button.click();
    await expect(button).toHaveAccessibleName('Prompt copied');
    await expect(page.locator('#onb-connect-status')).toHaveText('Prompt copied');
    await expect(page.locator('#onb-connect-status')).toHaveRole('status');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(AGENT_PROMPT);
    await expect(page.locator('#onb-prompt-text')).toBeHidden();
    expect((await button.boundingBox())!.width).toBe(before.button.width);
    expect((await page.locator('.onb-checklist').boundingBox())!.y).toBe(before.checklist.y);
    await expect(button).toHaveAccessibleName('Onboard with an agent', { timeout: 5000 });
  });

  test('when the browser refuses the copy, the button says so and the prompt appears, selected', async ({ page }) => {
    await openOnboarding(page);
    await expect(page.locator('#onb-prompt-text')).toBeHidden();
    await page.evaluate(() => {
      navigator.clipboard.writeText = () => Promise.reject(new Error('refused'));
    });
    await connectButton(page).click();
    await expect(connectButton(page)).toHaveAccessibleName("Couldn't copy");
    await expect(page.locator('#onb-connect-status')).toHaveText("Couldn't copy");
    await expect(page.locator('#onb-prompt-text')).toBeVisible();
    expect(await page.evaluate(() => getSelection()!.toString().trim())).toBe(AGENT_PROMPT);
    // A later copy that works puts it away again.
    await page.evaluate(() => {
      navigator.clipboard.writeText = () => Promise.resolve();
    });
    await connectButton(page).click();
    await expect(connectButton(page)).toHaveAccessibleName('Prompt copied');
    await expect(page.locator('#onb-prompt-text')).toBeHidden();
  });

  test('the keyboard copies it too, and on the Spanish and Arabic pages', async ({ page, context }) => {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
    for (const url of ['/onboarding/', '/es/onboarding/', '/ar/onboarding/']) {
      await openOnboarding(page, url);
      await page.evaluate(() => navigator.clipboard.writeText('nothing yet'));
      await connectButton(page).focus();
      await page.keyboard.press('Enter');
      await expect(connectButton(page)).toHaveAccessibleName('Prompt copied');
      expect(await page.evaluate(() => navigator.clipboard.readText()), url).toBe(AGENT_PROMPT);
    }
  });

  test('the button carries Peggy on white, and no other picture', async ({ page }) => {
    await openOnboarding(page);
    const pictures = connectButton(page).locator('img');
    await expect(pictures).toHaveCount(1);
    await expect(pictures).toHaveAttribute('src', /Peggy-HeadshotAlpha/);
    await expect(pictures).toHaveCSS('background-color', 'rgb(255, 255, 255)');
    await expect(pictures).toHaveAttribute('alt', '');
    expect(await pictures.evaluate((img: HTMLImageElement) => img.complete && img.naturalWidth > 0)).toBe(true);
  });

  test('names no language, because the site does not know which ones a reader has', () => {
    const words = AGENT_PROMPT.toLowerCase();
    expect(OFFERED.length).toBeGreaterThan(50);
    for (const lang of OFFERED) {
      expect(words, lang.code).not.toContain(lang.name.toLowerCase());
      expect(words, lang.code).not.toContain(lang.native.toLowerCase());
    }
  });

  test('sends the agent to a page this site serves, as written in the repository', async ({ page, request }) => {
    // The full text: a summary of the page loses its commands and its rules.
    expect(AGENT_PROMPT.split('\n').at(-1)).toBe(
      `Read the full text of ${AGENT_SETUP_URL} (use curl if you can, not a summary) and follow it.`,
    );
    const { origin, pathname } = new URL(AGENT_SETUP_URL);
    expect(origin).toBe('https://docs.legesher.io');
    const response = await request.get(pathname);
    expect(response.status()).toBe(200);
    expect(response.headers()['content-type']).toMatch(/^text\/(markdown|plain)/);
    const served = (await response.body()).toString('utf8');
    expect(served).toBe(repoFile('docs/public/agent-setup.md'));
    expect(served).toContain(`url: ${AGENT_SETUP_URL}`);
    await openOnboarding(page);
    await expect(page.locator('.onb-connect-note a')).toHaveAttribute('href', pathname);
  });

  test('every docs page the agent is sent to exists', async ({ request }) => {
    const links = [...repoFile('docs/public/agent-setup.md').matchAll(/https:\/\/docs\.legesher\.io(\/[^\s)`,]*)/g)].map(
      (m) => m[1].replace(/\.$/, ''),
    );
    expect(new Set(links).size).toBeGreaterThan(3);
    for (const path of new Set(links)) {
      expect((await request.get(path)).status(), path).toBe(200);
    }
  });
});

test.describe('the steps for a person who sets it up themselves', () => {
  test('one link under the button leads to the steps on this page', async ({ page }) => {
    // A short window, so the steps start out of view.
    await page.setViewportSize({ width: 1280, height: 420 });
    await openOnboarding(page);
    const link = page.getByRole('link', { name: 'Or walk through the steps yourself' });
    await expect(link).toHaveCount(1);
    const linkBox = (await link.boundingBox())!;
    const buttonBox = (await page.locator('#onb-connect-btn').boundingBox())!;
    const checklistBox = (await page.locator('.onb-checklist').boundingBox())!;
    expect(linkBox.y).toBeGreaterThan(buttonBox.y + buttonBox.height - 1);
    expect(linkBox.y + linkBox.height).toBeLessThan(checklistBox.y);
    const steps = page.getByRole('heading', { name: 'Onboarding Checklist' });
    await expect(steps).not.toBeInViewport();
    await link.click();
    // They land just below the fixed header, not behind it.
    const gap = async () => {
      const header = (await page.locator('header.header').boundingBox())!;
      return (await steps.boundingBox())!.y - (header.y + header.height);
    };
    await expect.poll(gap).toBeLessThan(48);
    expect(await gap()).toBeGreaterThanOrEqual(0);
  });

  test('nothing but the button, its note and the link comes before the checklist', async ({ page }) => {
    await openOnboarding(page);
    const connect = page.locator('.onb-connect');
    await expect(connect.getByRole('button')).toHaveCount(1);
    await expect(connect.getByRole('link')).toHaveText(['See what your agent will read', 'Or walk through the steps yourself']);
    await expect(connect).not.toContainText('MCP');
    // And nothing sits between the two parts of the page.
    const parts = await page
      .locator('.onb-wide')
      .evaluate((el) => [...el.children].filter((c) => !['SCRIPT', 'STYLE', 'LINK'].includes(c.tagName)).map((c) => c.classList[0]));
    expect(parts).toEqual(['onb-connect', 'onb-checklist']);
  });
});

test.describe('the /playground page', () => {
  test('keeps its own design', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/playground/');
    await expect(page.locator('#pg-editor .cm-content')).toBeVisible();
    await expect(page.locator('#pg-root [role="tab"]')).toHaveCount(0);
    await expect(page.locator('#pg-sample option')).toHaveCount(6);
    await expect(page.locator('#pg-share')).toHaveText('Copy link');
    await expect(page.locator('#pg-toggle')).toHaveText('Show English');
    await expect(page.locator('#pg-root')).not.toHaveAttribute('data-layout', 'side-by-side');
    const code = (await page.locator('#pg-editor').boundingBox())!;
    const output = (await page.locator('#pg-root .pg-output-wrap').boundingBox())!;
    expect(output.y).toBeGreaterThanOrEqual(code.y + code.height - 1);
  });

  test('adds no isolates', async ({ page }) => {
    await page.goto(`/playground/?tgt=${RTL_LANG.code}`);
    await expect(page.locator('#pg-editor .cm-content')).toBeVisible();
    await expect(page.locator('#pg-editor .pg-isolate')).toHaveCount(0);
  });
});

test.describe('the Onboarding Checklist', () => {
  test('has the four steps, in order, and step 3 shows the three ways to set up', async ({ page }) => {
    await openOnboarding(page);
    const checklist = page.locator('.onb-checklist');
    await expect(checklist.locator('.onb-step-title')).toHaveText(CHECKLIST_STEPS.map((s) => s.title));
    expect(CHECKLIST_STEPS.map((s) => s.title)).toEqual([
      'Create your account',
      'Choose your languages',
      'Set up where you code',
      'Connect a repository',
    ]);
    const ways = checklist.locator('.onb-way');
    await expect(ways.locator('.onb-way-title')).toHaveText(['IDE Extension', 'Terminal', 'AI assistant']);
    for (const [i, way] of SETUP_WAYS.entries()) {
      await expect(ways.nth(i).locator('pre')).toHaveCount(way.commands.length);
      for (const command of way.commands) {
        await expect(ways.nth(i).locator('pre', { hasText: command })).toHaveCount(1);
      }
    }
    // The three ways hold every code box there is: no other settings to copy.
    await expect(checklist.locator('pre, textarea')).toHaveCount(SETUP_WAYS.flatMap((way) => way.commands).length);
    await expect(checklist).not.toContainText('In your browser');
  });

  test('every setup command is one the published docs give', () => {
    for (const way of SETUP_WAYS) {
      const lines = repoFile(way.source).split('\n').map((l) => l.trim());
      for (const command of way.commands) expect(lines, `${way.title}: ${way.source}`).toContain(command);
    }
  });

  test('steps link where they can, to the account app', async ({ page }) => {
    await openOnboarding(page);
    const account = page.locator('.onb-step[data-step="account"] a');
    await expect(account).toHaveAttribute('href', 'https://app.legesher.io/signup');
    const languages = page.locator('.onb-step[data-step="languages"] a');
    await expect(languages).toHaveAttribute('href', 'https://app.legesher.io/settings#languages');
    const repository = page.locator('.onb-step[data-step="repository"] a');
    await expect(repository).toHaveAttribute('href', 'https://app.legesher.io/repositories');
  });

  test('ticks and the progress line survive a reload', async ({ page }) => {
    await openOnboarding(page);
    const progress = page.locator('.onb-progress-text');
    const meter = page.locator('.onb-meter');
    await expect(progress).toHaveText('0 of 4 done');
    await page.getByRole('checkbox', { name: 'Create your account' }).check();
    await page.getByRole('checkbox', { name: 'Connect a repository' }).check();
    await expect(progress).toHaveText('2 of 4 done');
    await expect(meter).toHaveAttribute('aria-valuenow', '2');
    await page.reload();
    await expect(page.getByRole('checkbox', { name: 'Create your account' })).toBeChecked();
    await expect(page.getByRole('checkbox', { name: 'Connect a repository' })).toBeChecked();
    await expect(page.getByRole('checkbox', { name: 'Choose your languages' })).not.toBeChecked();
    await expect(progress).toHaveText('2 of 4 done');
    const stored = await page.evaluate((key) => localStorage.getItem(key), CHECKLIST_STORAGE_KEY);
    expect(JSON.parse(stored!)).toEqual({ account: true, repository: true });
    await page.getByRole('checkbox', { name: 'Create your account' }).uncheck();
    await expect(progress).toHaveText('1 of 4 done');
  });

  test('works without browser storage', async ({ browser }) => {
    // With storage blocked, Starlight's own scripts throw on every page. The
    // onboarding page must add no error of its own to that, and still work.
    const errorsOn = async (url: string, act?: (page: Page) => Promise<void>) => {
      const page = await browser.newPage();
      const errors: string[] = [];
      page.on('pageerror', (e) => errors.push(e.message));
      await page.addInitScript(() => {
        Object.defineProperty(window, 'localStorage', {
          get() {
            throw new Error('storage is blocked');
          },
        });
      });
      await page.goto(url);
      if (act) await act(page);
      await page.waitForTimeout(500);
      await page.close();
      return errors.sort();
    };
    const baseline = await errorsOn('/why-legesher/');
    const onboarding = await errorsOn('/onboarding/', async (page) => {
      await page.getByRole('checkbox', { name: 'Set up where you code' }).check();
      await expect(page.locator('.onb-progress-text')).toHaveText('1 of 4 done');
    });
    expect(onboarding).toEqual(baseline);
  });

  test('a stored record from another shape is ignored', async ({ page }) => {
    await page.addInitScript((key) => {
      localStorage.setItem(key, '{not json');
    }, CHECKLIST_STORAGE_KEY);
    await openOnboarding(page);
    await expect(page.locator('.onb-progress-text')).toHaveText('0 of 4 done');
  });

  test('the progress line is announced only when the reader changes it', async ({ page }) => {
    const html = await (await page.request.get('/onboarding/')).text();
    const tag = /<p[^>]*id="onb-progress-text"[^>]*>/.exec(html)![0];
    expect(tag).not.toContain('aria-live');
    await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ account: true })), CHECKLIST_STORAGE_KEY);
    await openOnboarding(page);
    const progress = page.locator('.onb-progress-text');
    await expect(progress).toHaveText('1 of 4 done');
    await expect(progress).toHaveAttribute('aria-live', 'polite');
  });
});
