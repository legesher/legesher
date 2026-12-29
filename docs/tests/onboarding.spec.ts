import { readdirSync, readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

import {
  AGENTS,
  AGENT_PROMPT,
  AGENT_SETUP_URL,
  SETUP_WAYS,
  CHECKLIST_STEPS,
  CHECKLIST_STORAGE_KEY,
} from '../src/onboarding/steps';

// The onboarding page: "What will you build now?", Onboard with an agent, the
// playground in its side-by-side layout, and the Onboarding Checklist.
// Everything the assertions compare against is read from the artifacts the
// site itself reads (docs/generated/) or from the published documents the
// page's steps come from.

const RUN_PYODIDE = process.env.PLAYGROUND_SKIP_PYODIDE !== '1';

type LangMeta = { code: string; native: string; name: string; rtl: boolean };
type OnboardingExample = {
  slug: string;
  file: string;
  variants: Record<string, { code: string }>;
  pro: Record<string, { code: string; identifier_glossary: Record<string, string> }>;
  pro_note: string;
};
const generated = (path: string) =>
  JSON.parse(readFileSync(new URL(`../generated/${path}`, import.meta.url), 'utf8'));
const VENDORED = new Set(
  Object.keys(
    JSON.parse(readFileSync(new URL('../public/wheels/wheels-manifest.json', import.meta.url), 'utf8')).packs,
  ),
);
const OFFERED = (generated('snippet-langs.json') as LangMeta[]).filter((l) => VENDORED.has(l.code));
const EXAMPLES = ['hello-world', 'loops', 'functions'].map(
  (slug) => generated(`onboarding/${slug}.json`) as OnboardingExample,
);
const RTL_LANG = OFFERED.find((l) => l.rtl)!;
const PRO_LANGS = [...new Set(EXAMPLES.flatMap((e) => Object.keys(e.pro)))];
const DEFAULT_LANG = 'si';

const repoFile = (path: string) => readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8');
const collapse = (text: string) => text.replace(/\s+/g, ' ').trim();

async function openOnboarding(page: Page, url = '/onboarding/') {
  await page.goto(url);
  await expect(page.locator('#pg-editor .cm-content')).toBeVisible();
}

const editorText = (page: Page) =>
  page.evaluate(() =>
    Array.from(document.querySelectorAll('#pg-editor .cm-line'))
      .map((line) => line.textContent)
      .join('\n'),
  );

const variant = (slug: string, lang: string) => EXAMPLES.find((e) => e.slug === slug)!.variants[lang].code;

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
    // Top to bottom: heading, playground, checklist.
    const pgBox = (await page.locator('#pg-root').boundingBox())!;
    const checklistBox = (await page.locator('.onb-checklist').boundingBox())!;
    expect(pgBox.y).toBeGreaterThan(h1Box.y);
    expect(checklistBox.y).toBeGreaterThan(pgBox.y + pgBox.height - 1);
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
    const before = { button: (await button.boundingBox())!, playground: (await page.locator('#pg-root').boundingBox())! };
    await button.click();
    await expect(button).toHaveAccessibleName('Prompt copied');
    await expect(page.locator('#onb-connect-status')).toHaveText('Prompt copied');
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(AGENT_PROMPT);
    await expect(page.locator('#onb-prompt-text')).toBeHidden();
    expect((await button.boundingBox())!.width).toBe(before.button.width);
    expect((await page.locator('#pg-root').boundingBox())!.y).toBe(before.playground.y);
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
    await expect(page.locator('#onb-prompt-text')).toBeVisible();
    expect(await page.evaluate(() => getSelection()!.toString().trim())).toBe(AGENT_PROMPT);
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
    expect(AGENT_PROMPT).toContain(AGENT_SETUP_URL);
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

test.describe('the MCP server steps under Onboard with an agent', () => {
  test('list the agents without a press, and picking one shows its one step', async ({ page }) => {
    await openOnboarding(page);
    const panel = page.locator('#onb-agents');
    await expect(panel).toBeVisible();
    for (const agent of AGENTS) {
      await expect(panel.getByRole('button', { name: agent.name, exact: true })).toBeVisible();
    }
    await expect(panel.locator('.onb-agent-step:visible')).toHaveCount(0);
    for (const agent of AGENTS) {
      await panel.getByRole('button', { name: agent.name, exact: true }).click();
      await expect(panel.getByRole('button', { name: agent.name, exact: true })).toHaveAttribute(
        'aria-pressed',
        'true',
      );
      const visible = panel.locator('.onb-agent-step:visible');
      await expect(visible).toHaveCount(1);
      await expect(visible).toHaveAttribute('data-agent', agent.id);
      await expect(visible.locator('pre')).toContainText(agent.code.split('\n')[0]);
    }
  });

  test('lists every client the MCP server documents, with the step it documents', () => {
    // The list is the server's published client configuration, nothing invented:
    // each name is a heading there, each location sentence is its text, each
    // command is a line of its block, and each config is its JSON without the
    // optional `env` block (which the README says to drop for the quiet default).
    const readme = repoFile('libs/mcp/README.md');
    const section = readme.split('## Client configuration')[1].split(/\n## /)[0];
    const headings = [...section.matchAll(/^### (.+)$/gm)].map((m) => m[1].trim());
    expect(AGENTS.map((a) => a.name)).toEqual(headings);
    const dropEnv = (value: unknown): unknown => {
      if (Array.isArray(value)) return value.map(dropEnv);
      if (value && typeof value === 'object') {
        return Object.fromEntries(
          Object.entries(value).filter(([k]) => k !== 'env').map(([k, v]) => [k, dropEnv(v)]),
        );
      }
      return value;
    };
    for (const agent of AGENTS) {
      const body = section.split(`### ${agent.name}\n`)[1].split(/\n### /)[0];
      const block = /```(\w+)\n([\s\S]*?)```/.exec(body)!;
      if (agent.where) {
        const prose = body.slice(0, block.index);
        expect(collapse(prose), `${agent.name}: where`).toContain(collapse(agent.where));
      }
      if (agent.lang === 'json') {
        expect(block[1]).toBe('json');
        expect(JSON.parse(agent.code), agent.name).toEqual(dropEnv(JSON.parse(block[2])));
      } else {
        expect(block[2].split('\n'), agent.name).toContain(agent.code);
      }
    }
  });
});

test.describe('the playground in its side-by-side layout', () => {
  test('shows three example files as tabs, with no sample picker and no Copy link', async ({ page }) => {
    await openOnboarding(page);
    const tabs = page.locator('#pg-root [role="tab"]');
    await expect(tabs).toHaveText(EXAMPLES.map((e) => e.file));
    await expect(tabs.first()).toHaveAttribute('aria-selected', 'true');
    await expect(page.locator('#pg-sample')).toHaveCount(0);
    await expect(page.locator('#pg-share')).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Copy link' })).toHaveCount(0);
    expect(await editorText(page)).toBe(variant('hello-world', DEFAULT_LANG));
    for (const example of EXAMPLES) {
      await page.getByRole('tab', { name: example.file }).click();
      await expect(page.getByRole('tab', { name: example.file })).toHaveAttribute('aria-selected', 'true');
      await expect.poll(() => editorText(page)).toBe(variant(example.slug, DEFAULT_LANG));
    }
  });

  test('the community view keeps the comment and docstring as written', async ({ page }) => {
    await openOnboarding(page);
    for (const example of EXAMPLES) {
      const english = example.variants.en.code;
      const comment = english.split('\n').find((line) => line.startsWith('#'))!;
      expect(example.variants[DEFAULT_LANG].code).toContain(comment);
      expect(example.variants[DEFAULT_LANG].code).not.toBe(english);
    }
    await expect(page.locator('#pg-editor .cm-content')).toContainText(
      EXAMPLES[0].variants.en.code.split('\n')[0],
    );
  });

  test('opens on Sinhala, or on the language named in the link when it is not English', async ({ page }) => {
    // The docs-wide code-language preference does not apply here.
    await page.addInitScript(() => {
      try {
        localStorage.setItem('legesher-snippet-lang', 'es');
      } catch {
        /* no storage */
      }
    });
    const cases: [string, string][] = [
      ['/onboarding/', DEFAULT_LANG],
      ['/onboarding/?tgt=fr', 'fr'],
      [`/onboarding/?tgt=${RTL_LANG.code}`, RTL_LANG.code],
      ['/onboarding/?tgt=en', DEFAULT_LANG],
      ['/onboarding/?tgt=xx', DEFAULT_LANG],
      ['/onboarding/?lang=fr', DEFAULT_LANG],
    ];
    for (const [url, lang] of cases) {
      await openOnboarding(page, url);
      await expect(page.locator('#pg-lang'), url).toHaveValue(lang);
      expect(await editorText(page), url).toBe(variant('hello-world', lang));
      await expect(page.locator('#pg-view-source'), url).toHaveText(OFFERED.find((l) => l.code === lang)!.native);
    }
  });

  test('Sinhala is offered', async ({ page }) => {
    await openOnboarding(page);
    await expect(page.locator(`#pg-lang option[value="${DEFAULT_LANG}"]`)).toHaveCount(1);
  });

  test('the page leaves its address alone while the code is edited', async ({ page }) => {
    await openOnboarding(page, '/onboarding/?tgt=fr');
    await page.locator('#pg-editor .cm-content').click();
    await page.keyboard.type('x');
    await page.waitForTimeout(800);
    expect(new URL(page.url()).search).toBe('?tgt=fr');
  });

  test('the language half opens the list of languages, and English switches the view', async ({ page }) => {
    await openOnboarding(page);
    const source = page.locator('#pg-view-source');
    const english = page.locator('#pg-view-en');
    await expect(source).toHaveAttribute('aria-pressed', 'true');
    await expect(english).toHaveAttribute('aria-pressed', 'false');
    // The list sits in the language half of the switch.
    const pick = (await page.locator('#pg-lang').boundingBox())!;
    const half = (await page.locator('.pg-viewseg').boundingBox())!;
    expect(pick.x).toBeGreaterThanOrEqual(half.x - 1);
    expect(pick.x + pick.width).toBeLessThanOrEqual(half.x + half.width + 1);

    await english.click();
    await expect(english).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => editorText(page)).toBe(variant('hello-world', 'en'));
    await source.click();
    await expect(source).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => editorText(page)).toBe(variant('hello-world', DEFAULT_LANG));

    await page.locator('#pg-lang').selectOption('fr');
    await expect(source).toHaveText(OFFERED.find((l) => l.code === 'fr')!.native);
    await expect.poll(() => editorText(page)).toBe(variant('hello-world', 'fr'));

    // With English chosen as the language, the switch shows English alone.
    await page.locator('#pg-lang').selectOption('en');
    await expect(source).toHaveText('English');
    await expect(english).toBeHidden();
  });

  test('Pro is offered only for a language with a generated Pro view', async ({ page }) => {
    await openOnboarding(page);
    const pro = page.getByRole('button', { name: 'Pro', exact: true });
    const community = page.getByRole('button', { name: 'Community', exact: true });
    await expect(community).toHaveAttribute('aria-pressed', 'true');
    for (const lang of OFFERED) {
      await page.locator('#pg-lang').selectOption(lang.code);
      const hasPro = EXAMPLES.some((e) => e.pro[lang.code]);
      await expect(pro, lang.code).toHaveAttribute('aria-disabled', String(!hasPro));
    }
  });

  test('a Pro button with no view stays reachable and says why', async ({ page }) => {
    await openOnboarding(page);
    const pro = page.getByRole('button', { name: 'Pro', exact: true });
    test.skip(EXAMPLES[0].pro[DEFAULT_LANG] != null, 'the default language has a Pro view');
    await expect(pro).toHaveAttribute('aria-disabled', 'true');
    await expect(pro).toHaveAccessibleDescription('No Pro view yet.');
    await pro.focus();
    await expect(pro).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(pro).toHaveAttribute('aria-pressed', 'false');
    await expect(page.getByRole('button', { name: 'Community', exact: true })).toHaveAttribute('aria-pressed', 'true');
  });

  test('Pro shows the generated view, marked as model output, and Community returns', async ({ page }) => {
    // A stand-in Pro view injected into the page's data, so the Pro path is
    // exercised whether or not generated views exist yet. The stand-in is the
    // Community code with one name replaced by a test string.
    const marker = 'ශ්‍රී';
    const standIn = variant('hello-world', DEFAULT_LANG).replace(/\bgreet\b/g, marker);
    await page.route('**/onboarding/', async (route) => {
      const response = await route.fetch();
      let html = await response.text();
      html = html.replace(
        /(<script type="application\/json" id="pg-data">)([\s\S]*?)(<\/script>)/,
        (_m, open, json, close) => {
          const data = JSON.parse(json);
          const hello = data.samples.find((s: { slug: string }) => s.slug === 'hello-world');
          hello.pro = { [DEFAULT_LANG]: { code: standIn, identifier_glossary: { greet: marker } } };
          return open + JSON.stringify(data).replace(/</g, '\\u003c') + close;
        },
      );
      await route.fulfill({ response, body: html });
    });
    await openOnboarding(page);
    const pro = page.getByRole('button', { name: 'Pro', exact: true });
    await expect(pro).toHaveAttribute('aria-disabled', 'false');
    await pro.click();
    await expect(pro).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => editorText(page)).toBe(standIn);
    await expect(page.locator('#pg-pro-note')).toBeVisible();
    await expect(page.locator('#pg-pro-note')).toHaveText(EXAMPLES[0].pro_note);
    // Another example has no Pro view: the page falls back to Community.
    await page.getByRole('tab', { name: 'loops.py' }).click();
    await expect(pro).toHaveAttribute('aria-disabled', 'true');
    await expect(page.getByRole('button', { name: 'Community', exact: true })).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => editorText(page)).toBe(variant('loops', DEFAULT_LANG));
    await expect(page.locator('#pg-pro-note')).toBeHidden();
  });

  test('code on the left and output on the right, in one frame; output under the code on a phone', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await openOnboarding(page);
    let code = (await page.locator('#pg-editor').boundingBox())!;
    let output = (await page.locator('#pg-root .pg-output-wrap').boundingBox())!;
    expect(output.x).toBeGreaterThanOrEqual(code.x + code.width - 1);
    expect(Math.abs(output.y - code.y)).toBeLessThan(code.height);

    await page.setViewportSize({ width: 390, height: 844 });
    code = (await page.locator('#pg-editor').boundingBox())!;
    output = (await page.locator('#pg-root .pg-output-wrap').boundingBox())!;
    expect(output.y).toBeGreaterThanOrEqual(code.y + code.height - 1);
    const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(scrollWidth).toBeLessThanOrEqual(390);
  });

  test('a right-to-left language mirrors the frame: code on the right', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await openOnboarding(page, `/onboarding/?tgt=${RTL_LANG.code}`);
    await expect(page.locator('#pg-root')).toHaveAttribute('dir', 'rtl');
    await expect(page.locator('#pg-output')).toHaveAttribute('dir', 'rtl');
    const code = (await page.locator('#pg-editor').boundingBox())!;
    const output = (await page.locator('#pg-root .pg-output-wrap').boundingBox())!;
    expect(code.x).toBeGreaterThanOrEqual(output.x + output.width - 1);
  });

  test('the /playground page keeps its design', async ({ page }) => {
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

  test('Run shows what the example prints', async ({ page }) => {
    test.skip(!RUN_PYODIDE, 'PLAYGROUND_SKIP_PYODIDE=1');
    test.setTimeout(120_000);
    await openOnboarding(page);
    await page.locator('#pg-run').click();
    await expect(page.locator('#pg-output')).toContainText('Hello, world', { timeout: 110_000 });
    await page.getByRole('tab', { name: 'functions.py' }).click();
    await page.locator('#pg-run').click();
    await expect(page.locator('#pg-output')).toContainText('[0, 1, 1, 2, 3, 5, 8, 13]', { timeout: 30_000 });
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
      await expect(page.locator('#pg-editor .cm-content')).toBeVisible();
      await page.getByRole('checkbox', { name: 'Set up where you code' }).check();
      await expect(page.locator('.onb-progress-text')).toHaveText('1 of 4 done');
      await page.getByRole('tab', { name: 'loops.py' }).click();
      await expect(page.getByRole('tab', { name: 'loops.py' })).toHaveAttribute('aria-selected', 'true');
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
});

test('every onboarding example is in the generated artifacts', () => {
  const files = readdirSync(new URL('../generated/onboarding/', import.meta.url))
    .filter((name) => name.endsWith('.json'))
    .sort();
  expect(files).toEqual(['functions.json', 'hello-world.json', 'loops.json']);
});

test.describe('fix pass', () => {
  test('in right-to-left code, a left-to-right comment keeps its # at its start', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await openOnboarding(page, `/onboarding/?tgt=${RTL_LANG.code}`);
    await page.getByRole('tab', { name: 'loops.py' }).click();
    const comment = EXAMPLES.find((e) => e.slug === 'loops')!.variants.en.code.split('\n')[0];
    const firstWord = comment.split(' ')[1];
    const lastWord = comment.split(' ').at(-1)!;
    await expect(page.locator('#pg-editor .cm-line').first()).toHaveText(comment);
    // Each comment and string is an isolate that takes its own direction.
    const isolate = page.locator('#pg-editor .cm-line').first().locator('[dir="auto"]');
    await expect(isolate).toHaveCount(1);
    await expect(isolate).toHaveText(comment);
    const boxes = await page.evaluate(
      ([text, first, last]) => {
        const line = document.querySelector('#pg-editor .cm-line')!;
        const box = (needle: string) => {
          const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
          for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const at = (node.textContent ?? '').indexOf(needle);
            if (at < 0) continue;
            const range = document.createRange();
            range.setStart(node, at);
            range.setEnd(node, at + needle.length);
            const r = range.getBoundingClientRect();
            return { left: r.left, right: r.right };
          }
          return null;
        };
        void text;
        return { hash: box('#'), first: box(first), last: box(last) };
      },
      [comment, firstWord, lastWord],
    );
    // Read left to right: "#", then the first word, then the last with its full stop.
    expect(boxes.hash!.right).toBeLessThanOrEqual(boxes.first!.left + 1);
    expect(boxes.first!.right).toBeLessThanOrEqual(boxes.last!.left + 1);
  });

  test('the /playground page adds no isolates', async ({ page }) => {
    await page.goto(`/playground/?tgt=${RTL_LANG.code}`);
    await expect(page.locator('#pg-editor .cm-content')).toBeVisible();
    await expect(page.locator('#pg-editor .pg-isolate')).toHaveCount(0);
  });

  test('the side-by-side layout colours from the runtime version\'s terms', async ({ page }) => {
    // The examples are spelled from the pack version the runtime reads; the
    // highlight terms the page loads for the default language must hold the
    // same words, read off the generated variant.
    const runtimeTerms = JSON.parse(
      readFileSync(new URL(`../generated/onboarding/highlight-terms/${DEFAULT_LANG}.json`, import.meta.url), 'utf8'),
    ) as { k: string[]; b: string[] };
    const words = new Set(variant('hello-world', DEFAULT_LANG).match(/[\p{L}\p{M}_\u200d]+/gu) ?? []);
    const runtimeWords = [...runtimeTerms.k, ...runtimeTerms.b].filter((w) => words.has(w));
    expect(runtimeWords.length).toBeGreaterThan(0);
    const bodies: string[] = [];
    page.on('response', async (response) => {
      if (new RegExp(`/${DEFAULT_LANG}\\.[^/]*\\.js$`).test(response.url())) bodies.push(await response.text());
    });
    await openOnboarding(page);
    await expect.poll(() => bodies.length).toBeGreaterThan(0);
    for (const word of runtimeWords) expect(bodies.join('\n'), word).toContain(word);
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

  test('the agent steps and the setup commands share one frameless style', async ({ page }) => {
    await openOnboarding(page);
    await page.locator('#onb-agents').getByRole('button', { name: 'Claude Code', exact: true }).click();
    const agentFrame = page.locator('.onb-agent-step:visible .expressive-code .frame');
    const wayFrame = page.locator('.onb-way .expressive-code .frame').first();
    expect(await agentFrame.getAttribute('class')).toBe(await wayFrame.getAttribute('class'));
  });
});
