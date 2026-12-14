import { readFileSync } from 'node:fs';

import { expect, test, type Page } from '@playwright/test';

// The "Review your language pack" page: the language-tag table, the stage ladder
// and the What happens next flow, in every docs language. What the assertions
// compare against is read from the artifacts the page itself reads
// (docs/generated/) and from its labels file.

const generated = (path: string) =>
  JSON.parse(readFileSync(new URL(`../generated/${path}`, import.meta.url), 'utf8'));
const TEMPLATES = generated('review-templates.json') as { tag: string; name: string; native: string; template: string }[];
const STAGES = generated('pack-stages.json') as string[];
const LABELS = JSON.parse(
  readFileSync(new URL('../src/review/labels.json', import.meta.url), 'utf8'),
) as Record<string, { stages: Record<string, string> }>;

const PAGES: Record<string, string> = Object.fromEntries(
  Object.keys(LABELS).map((lang) => [
    lang,
    `${lang === 'en' ? '' : `/${lang}`}/contribute/review-a-language-pack/`,
  ]),
);

const stageBoxes = async (page: Page) =>
  page.locator('.lg-ladder li').evaluateAll((items) =>
    items.map((item) => {
      const box = item.querySelector('.lg-ladder-stage')!.getBoundingClientRect();
      return { stage: (item as HTMLElement).dataset.stage, x: box.x, y: box.y, text: item.querySelector('.lg-ladder-stage')!.textContent };
    }),
  );

for (const [lang, path] of Object.entries(PAGES)) {
  test.describe(`review page (${lang})`, () => {
    test.use({ viewport: { width: 1280, height: 900 } });

    test('the tag table lists every template, collapsed until opened', async ({ page }) => {
      await page.goto(path);
      const details = page.locator('details.lg-templates');
      await expect(details).toHaveCount(1);
      await expect(details).not.toHaveAttribute('open');
      await details.locator('summary').click();
      const links = details.locator('tbody tr td:last-child a');
      await expect(links).toHaveCount(TEMPLATES.length);
      const hrefs = await links.evaluateAll((as) => as.map((a) => a.getAttribute('href')));
      expect(hrefs).toEqual(
        TEMPLATES.map((t) => `https://github.com/legesher/in-your-language/blob/main/${t.template}`),
      );
      // Every page names each language as the registry does, English and native.
      const names = await details.locator('tbody tr').evaluateAll((rows) =>
        rows.map((row) => [...row.querySelectorAll('td')].slice(0, 2).map((td) => td.textContent!.trim())),
      );
      expect(names).toEqual(TEMPLATES.map((t) => [t.name, t.native]));
    });

    test('the ladder shows the library stages in order, read in the page direction', async ({ page }) => {
      await page.goto(path);
      await page.evaluate(() => document.fonts.ready);
      const boxes = await stageBoxes(page);
      expect(boxes.map((b) => b.stage)).toEqual(STAGES);
      expect(boxes.map((b) => b.text)).toEqual(STAGES.map((s) => LABELS[lang].stages[s]));
      const rtl = await page.evaluate(() => document.documentElement.dir === 'rtl');
      const xs = boxes.map((b) => b.x);
      const inOrder = [...xs].sort((a, b) => (rtl ? b - a : a - b));
      expect(xs, `stages run ${rtl ? 'right to left' : 'left to right'}`).toEqual(inOrder);
      // Each arrow points the way the page reads: mirrored on a right-to-left page.
      const flips = await page
        .locator('.lg-ladder-arrow')
        .evaluateAll((arrows) => arrows.map((a) => getComputedStyle(a).transform));
      expect(flips.length).toBe(STAGES.length - 1);
      for (const transform of flips) {
        expect(transform).toBe(rtl ? 'matrix(-1, 0, 0, 1, 0, 0)' : 'none');
      }
    });

    test("the flow draws the page's own steps, each with a number", async ({ page }) => {
      await page.goto(path);
      const steps = page.locator('.lg-flow > ol > li');
      await expect(steps).toHaveCount(5);
      const marks = await steps.evaluateAll((items) =>
        items.map((li) => ({
          number: getComputedStyle(li, '::before').content,
          leadIn: li.querySelector(':scope > p:first-child > strong:first-child') !== null,
        })),
      );
      for (const mark of marks) expect(mark).toEqual({ number: 'counter(lg-flow)', leadIn: true });
    });
  });
}

test.describe('review page on a phone', () => {
  test.use({ viewport: { width: 390, height: 844 } });

  for (const [lang, path] of Object.entries(PAGES)) {
    test(`${lang}: nothing scrolls the page sideways and the ladder stacks`, async ({ page }) => {
      await page.goto(path);
      await page.evaluate(() => document.querySelectorAll('details').forEach((d) => (d.open = true)));
      await page.evaluate(() => document.fonts.ready);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow, 'page width beyond the viewport, in pixels').toBe(0);
      const ys = (await stageBoxes(page)).map((b) => b.y);
      expect(ys).toEqual([...ys].sort((a, b) => a - b));
      expect(new Set(ys).size).toBe(ys.length);
    });
  }
});
