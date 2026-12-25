import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

// The pack reference pages show what the pack reference data holds: the list
// on the Supported Languages page and one page per language, in every site
// locale. Languages, words and release numbers are read from the data the site
// was built from, never listed here.
const dataDir = new URL('../pack-reference/', import.meta.url);
const read = (name: string) => JSON.parse(readFileSync(new URL(name, dataDir), 'utf-8'));

interface Entry {
  code: string;
  bcp47: string;
  rtl: boolean;
  deprecated: boolean;
  stage: string;
  release: string;
}
interface Row {
  term: string;
  english: string;
  word: string | null;
  from: string;
  earlier?: [string, string, string][];
}
interface Language extends Entry {
  python_versions: string[];
  sections: { id: string; rows: Row[] }[];
}

const index = read('index.json') as {
  package: { name: string; version: string };
  dataset: { name: string; revision: string };
  target: string;
  canonical_language: string;
  languages: Entry[];
};
const labels = JSON.parse(
  readFileSync(new URL('../src/pack-reference/labels.json', import.meta.url), 'utf-8'),
) as Record<string, { noWord: string }>;

// English is the root locale; every other key of the labels is a path prefix.
const locales = Object.keys(labels);
const prefix = (locale: string) => (locale === 'en' ? '' : `/${locale}`);
const listPath = (locale: string) => `${prefix(locale)}/reference/supported-languages/`;
const packPath = (locale: string, code: string) =>
  `${prefix(locale)}/reference/language-packs/${index.target}-${code}/`;

// The languages whose pages are compared row by row, each picked by what it
// is: the canonical language, one that is right to left, every language whose
// code is also a site locale, and every one with a word that differs by Python
// version. The first and last of the package stand in for the rest.
const languages = Object.fromEntries(
  index.languages.map((entry) => [entry.code, read(`languages/${entry.code}.json`) as Language]),
);
const hasEarlier = (language: Language) =>
  language.sections.some((section) => section.rows.some((row) => row.earlier));
const sampled = [
  ...new Set([
    index.canonical_language,
    index.languages[0].code,
    index.languages[index.languages.length - 1].code,
    ...index.languages.filter((entry) => entry.rtl).map((entry) => entry.code),
    ...index.languages.filter((entry) => locales.includes(entry.code)).map((entry) => entry.code),
    ...index.languages.filter((entry) => hasEarlier(languages[entry.code])).map((entry) => entry.code),
  ]),
];

test.use({ viewport: { width: 1280, height: 800 } });

test('the samples cover right-to-left, locale-coded and version-dependent languages', () => {
  expect(index.languages.some((entry) => entry.rtl)).toBe(true);
  expect(index.languages.some((entry) => locales.includes(entry.code) && entry.code !== 'en')).toBe(true);
  expect(index.languages.some((entry) => hasEarlier(languages[entry.code]))).toBe(true);
});

for (const locale of locales) {
  test(`the language list on ${listPath(locale)} has one row per language of the package`, async ({ page }) => {
    await page.goto(listPath(locale));
    const rows = await page.locator('.pack-language-list tbody tr').evaluateAll((trs) =>
      trs.map((tr) => ({
        code: tr.getAttribute('data-language'),
        href: tr.querySelector('a')?.getAttribute('href'),
        release: tr.querySelector('[data-release]')?.textContent?.trim(),
        stage: tr.querySelector('[data-stage]')?.getAttribute('data-stage'),
      })),
    );
    expect(rows).toEqual(
      index.languages.map((entry) => ({
        code: entry.code,
        href: packPath(locale, entry.code),
        release: entry.release,
        stage: entry.deprecated ? 'deprecated' : entry.stage,
      })),
    );
    // Every language of the list leads to a page, not only the sampled ones.
    for (const row of rows) {
      const response = await page.request.get(row.href!);
      expect(response.status(), `no page at ${row.href}`).toBe(200);
    }
  });

  test(`the links under ${packPath(locale, index.canonical_language)} lead to pages in the same site language`, async ({ page }) => {
    await page.goto(packPath(locale, index.canonical_language));
    const hrefs = await page
      .locator('.pack-links a')
      .evaluateAll((links) => links.map((link) => link.getAttribute('href')));
    // Back to the list, and on to the page that explains a review.
    expect(hrefs).toHaveLength(2);
    expect(hrefs[0]).toBe(listPath(locale));
    for (const href of hrefs) {
      expect(href, 'a path of this site, under this page language').toMatch(
        new RegExp(`^${prefix(locale)}/(?!(${locales.join('|')})/)[a-z]`),
      );
      const response = await page.request.get(href!);
      expect(response.status(), `no page at ${href}`).toBe(200);
    }
  });

  test(`the release details on ${listPath(locale)} name the package and the dataset once`, async ({ page }) => {
    await page.goto(listPath(locale));
    const pkg = page.locator('[data-release-detail="package"]');
    await expect(pkg).toHaveCount(1);
    await expect(pkg).toContainText(`${index.package.name} ${index.package.version}`);
    await expect(pkg.locator('a')).toHaveAttribute(
      'href',
      `https://pypi.org/project/${index.package.name}/${index.package.version}/`,
    );
    const dataset = page.locator('[data-release-detail="dataset"]');
    await expect(dataset).toHaveCount(1);
    await expect(dataset).toContainText(index.dataset.name);
    await expect(dataset).toContainText(index.dataset.revision);
    await expect(dataset.locator('a')).toHaveAttribute(
      'href',
      `https://huggingface.co/datasets/${index.dataset.name}/tree/${index.dataset.revision}`,
    );
  });

  for (const code of sampled) {
    const language = languages[code];

    test(`${packPath(locale, code)} leads with the language's release number and shows every word`, async ({ page }) => {
      await page.goto(packPath(locale, code));

      // The language's own number is the first fact on the page.
      const facts = page.locator('.pack-facts .pack-fact');
      await expect(facts.first().locator('dd')).toHaveText(language.release);
      await expect(page.locator('[data-fact="stage"]')).toHaveCount(1);

      // The package's and the dataset's numbers appear once, after the tables.
      await expect(page.locator('[data-release-detail]')).toHaveCount(2);
      const order = await page.evaluate(() => {
        const lastTable = [...document.querySelectorAll('table.pack-terms')].at(-1)!;
        const details = document.querySelector('[data-release-detail="package"]')!;
        return lastTable.compareDocumentPosition(details) & Node.DOCUMENT_POSITION_FOLLOWING;
      });
      expect(order, 'the release details follow the tables').toBeTruthy();

      // Every row of the data is on the page, with the word byte for byte.
      const shown = await page.locator('table.pack-terms tbody tr').evaluateAll((trs) =>
        trs.map((tr) => ({
          key: tr.getAttribute('data-term'),
          english: tr.querySelector('th code')?.textContent,
          word: tr.querySelector('[data-word] .pack-word')?.textContent ?? null,
          missing: tr.querySelector('[data-word] .pack-no-word')?.textContent ?? null,
          earlier: [...tr.querySelectorAll('.pack-earlier .pack-word')].map((el) => el.textContent),
        })),
      );
      const expected = language.sections.flatMap((section) =>
        section.rows.map((row) => ({
          key: `${section.id}.${row.term}`,
          english: row.english,
          word: row.word,
          missing: row.word === null ? labels[locale].noWord : null,
          earlier: (row.earlier ?? []).map(([, , word]) => word),
        })),
      );
      expect(shown).toEqual(expected);
    });

    test(`${packPath(locale, code)} draws its words in the language's direction and its menus in the page's`, async ({ page }) => {
      await page.goto(packPath(locale, code));
      const direction = language.rtl ? 'rtl' : 'ltr';
      const word = page.locator('table.pack-terms .pack-word').first();
      await expect(word).toHaveAttribute('dir', direction);
      await expect(word).toHaveAttribute('lang', language.bcp47);
      expect(await word.evaluate((el) => getComputedStyle(el).direction)).toBe(direction);
      // The Python name beside it is always left to right.
      const english = page.locator('table.pack-terms tbody th code').first();
      expect(await english.evaluate((el) => getComputedStyle(el).direction)).toBe('ltr');

      // The page's own interface is the locale's, whatever the language's code
      // is: a path segment equal to a site locale must not switch it.
      const own = {
        lang: await page.locator('html').getAttribute('lang'),
        dir: await page.locator('html').getAttribute('dir'),
        toc: await page.locator('#starlight__on-this-page').first().textContent(),
        search: await page.locator('site-search button[data-open-modal]').getAttribute('aria-label'),
      };
      await page.goto(listPath(locale));
      expect(own).toEqual({
        lang: await page.locator('html').getAttribute('lang'),
        dir: await page.locator('html').getAttribute('dir'),
        toc: await page.locator('#starlight__on-this-page').first().textContent(),
        search: await page.locator('site-search button[data-open-modal]').getAttribute('aria-label'),
      });
    });
  }
}

// The docs search, asked through the index the build wrote for the page's
// language: the first page found for each query and, when that is a language's
// page, the other pages found whose text has the query itself as a word.
interface Answer {
  query: string;
  first?: string;
  pack: boolean;
  after: string[];
}
const search = (page: Page, queries: string[]) =>
  page.evaluate(async (asked) => {
    const pagefind = await import(/* @vite-ignore */ `${location.origin}/pagefind/pagefind.js`);
    const isPack = (url: string) => url.includes('/reference/language-packs/');
    const answers: Answer[] = [];
    for (const query of asked) {
      const { results } = await pagefind.search(query);
      const first: string | undefined = results.length ? (await results[0].data()).url : undefined;
      const answer: Answer = { query, first, pack: first !== undefined && isPack(first), after: [] };
      if (answer.pack) {
        const literal = query.replace(/[\\^$.*+?()[\]{}|]/g, '\\$&');
        const word = new RegExp(`(?<![\\p{L}\\p{N}_])${literal}(?![\\p{L}\\p{N}_])`, 'iu');
        for (const found of await Promise.all(results.slice(1).map((result: any) => result.data()))) {
          if (!isPack(found.url) && word.test(found.content)) answer.after.push(found.url);
        }
      }
      answers.push(answer);
    }
    return answers;
  }, queries);

for (const locale of locales) {
  test(`a search for a Python name on ${listPath(locale)} finds a guide that has it before any language's page`, async ({ page }) => {
    await page.goto(listPath(locale));
    const names = languages[index.canonical_language].sections.flatMap((section) =>
      section.rows.map((row) => row.english),
    );
    const answers = await search(page, names);
    expect(answers.some((answer) => answer.first && !answer.pack), 'no guide has any of the names').toBe(true);
    const buried = answers.filter((answer) => answer.after.length > 0);
    expect(buried, "a guide that has the name comes after a language's page").toEqual([]);
  });

  test(`a search for a language on ${listPath(locale)} finds its page first`, async ({ page }) => {
    await page.goto(listPath(locale));
    // Each language by the name this page gives it.
    const listed = await page.locator('.pack-language-list tbody tr a').evaluateAll((links) =>
      links.map((link) => ({ name: link.textContent!.trim(), page: link.getAttribute('href') })),
    );
    expect(listed).toHaveLength(index.languages.length);
    const answers = await search(page, listed.map((row) => row.name));
    expect(answers.map(({ query, first }) => ({ name: query, page: first }))).toEqual(listed);
  });
}

test('the Supported Languages page states the counts of the package', async ({ page }) => {
  await page.goto(listPath('en'));
  const canonical = languages[index.canonical_language];
  const count = (id: string) =>
    canonical.sections.find((section) => section.id === id)!.rows.filter((row) => row.word !== null).length;
  const intro = page.locator('.sl-markdown-content > p').first();
  await expect(intro).toContainText(`${index.languages.length} languages`);
  await expect(intro).toContainText(
    `${count('keywords')} keywords, ${count('builtins')} builtins, and ${count('exceptions')} exceptions`,
  );
});

for (const locale of locales) {
  test(`the Python range stated on ${listPath(locale)} is one every language covers`, async ({ page }) => {
    await page.goto(listPath(locale));
    // The one sentence in bold with two Python versions in it.
    const stated = (await page.locator('.sl-markdown-content p strong').allTextContents())
      .map((text) => text.match(/\b3\.\d+\b/g) ?? [])
      .filter((versions) => versions.length === 2);
    expect(stated).toHaveLength(1);
    const without = index.languages
      .filter((entry) => !stated[0].every((version) => languages[entry.code].python_versions.includes(version)))
      .map((entry) => entry.code);
    expect(without, `languages that do not cover Python ${stated[0].join(' and ')}`).toEqual([]);
  });
}
