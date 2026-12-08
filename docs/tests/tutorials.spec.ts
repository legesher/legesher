import { readdirSync, readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

// The tutorials (docs/tutorials/, rendered by TutorialCode and TutorialWords)
// and the commands around them, on left-to-right and right-to-left pages.

const GENERATED = new URL('../generated/tutorials/', import.meta.url);
const SLUGS = readdirSync(GENERATED).map((f) => f.replace(/\.json$/, ''));
const payload = (slug: string) => JSON.parse(readFileSync(new URL(`${slug}.json`, GENERATED), 'utf-8'));

// Whether the first character of an element's first line is inside the
// element's visible box (not scrolled out of view).
const firstCharacterVisible = (page: Page, selector: string) =>
  page.locator(selector).evaluateAll((els) =>
    els.map((el) => {
      const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let node = walker.nextNode();
      while (node && !node.textContent!.trim()) node = walker.nextNode();
      if (!node) return { text: '', visible: true };
      const offset = node.textContent!.search(/\S/);
      const range = document.createRange();
      range.setStart(node, offset);
      range.setEnd(node, offset + 1);
      const char = range.getBoundingClientRect();
      const box = el.getBoundingClientRect();
      return {
        text: el.textContent!.trim().split('\n')[0],
        visible: char.left >= box.left - 1 && char.right <= box.right + 1,
      };
    }),
  );

test.describe('commands on right-to-left pages at phone width', () => {
  test.use({ viewport: { width: 390, height: 844 } });
  for (const path of ['/ar/getting-started/', '/ar/tutorials/recipe-book-arabic/']) {
    test(`every command on ${path} shows its start`, async ({ page }) => {
      await page.goto(path);
      const blocks = await firstCharacterVisible(page, '.expressive-code pre');
      expect(blocks.length).toBeGreaterThan(1);
      const hidden = blocks.filter((b) => !b.visible).map((b) => b.text);
      expect(hidden, 'commands whose start is scrolled out of view').toEqual([]);
    });
  }
});

test.describe('the tutorial programs', () => {
  for (const slug of SLUGS) {
    test(`${slug}: the program on the page is the program Copy gives`, async ({ page }) => {
      const { program, rtl } = payload(slug);
      await page.goto(`/tutorials/${slug}/`);
      const pre = page.locator('figure.lg-tut pre').first();
      expect(await pre.evaluate((el) => el.textContent)).toBe(program.code);
      await expect(pre).toHaveAttribute('dir', rtl ? 'rtl' : 'ltr');
    });
  }

  test("an Arabic comment in the English version keeps its # at the comment's start", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto('/tutorials/recipe-book-arabic/');
    const english = page.locator('figure.lg-tut', { hasText: 'recipes.py' });
    const marks = await english.locator('pre .lg-comment:not([dir])').evaluateAll((marks) =>
      marks.map((mark) => {
        const body = mark.nextElementSibling as HTMLElement;
        return { mark: mark.getBoundingClientRect().left, body: body.getBoundingClientRect().left, dir: body.dir };
      }),
    );
    expect(marks.length).toBeGreaterThan(0);
    for (const m of marks) {
      expect(m.dir).toBe('rtl');
      expect(m.mark, 'the # sits left of the comment in a left-to-right line').toBeLessThan(m.body);
    }
  });

  test('an excerpt names its lines and has no Copy button', async ({ page }) => {
    await page.goto('/tutorials/recipe-book-arabic/');
    const excerpt = page.locator('figure.lg-tut', { hasText: 'recipes.py' });
    await expect(excerpt.locator('.lg-tut-title')).toHaveText('recipes.py, lines 34 to 51');
    await expect(excerpt.locator('.lg-tut-copy')).toHaveCount(0);
  });

  test('labels follow the language of the content, not of the site', async ({ page }) => {
    // An untranslated page shows the English content under /es/.
    await page.goto('/es/tutorials/recipe-book-arabic/');
    await expect(page.locator('figure.lg-tut .lg-tut-copy').first()).toHaveText('Copy');
    // A translated page uses its own language.
    await page.goto('/es/tutorials/shopping-list-spanish/');
    await expect(page.locator('figure.lg-tut .lg-tut-copy').first()).toHaveText('Copiar');
  });
});
