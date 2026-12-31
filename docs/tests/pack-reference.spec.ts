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
  name: string;
  native: string;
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
  dataset: { name: string; revision: string | null };
  target: string;
  canonical_language: string;
  languages: Entry[];
};
const source = (name: string) =>
  JSON.parse(readFileSync(new URL(`../src/pack-reference/${name}`, import.meta.url), 'utf-8'));
type Label = 'title' | 'language' | 'native' | 'code' | 'release' | 'status' | 'rtl' | 'yes' | 'no';
type PageLabel = 'pythonVersions' | 'range' | 'python' | 'noWord' | 'needsReview';
const labels = source('labels.json') as Record<
  string,
  Record<Label | PageLabel, string> & Record<'stages' | 'sections', Record<string, string>>
>;
const languageNames = source('language-names.json') as Record<string, Record<string, string>>;

// English is the root locale; every other key of the labels is a path prefix.
const locales = Object.keys(labels);
const prefix = (locale: string) => (locale === 'en' ? '' : `/${locale}`);
const listPath = (locale: string) => `${prefix(locale)}/reference/supported-languages/`;
const packPath = (locale: string, code: string) =>
  `${prefix(locale)}/reference/language-packs/${index.target}-${code}/`;

// What a reader sees for a fact of the data, in a site language.
const fill = (template: string, values: Record<string, string>) =>
  template.replace(/\{(\w+)\}/g, (_, key) => values[key]);
// The site's own name for a language where it has one, else the platform's.
const nameIn = (locale: string, entry: Entry) => {
  if (locale === 'en') return entry.name;
  const platform = () => new Intl.DisplayNames([locale], { type: 'language' }).of(entry.bcp47)!;
  const name = languageNames[locale]?.[entry.code] ?? platform();
  return name.charAt(0).toLocaleUpperCase(locale) + name.slice(1);
};
const stageIn = (locale: string, entry: Entry) =>
  labels[locale].stages[entry.deprecated ? 'deprecated' : entry.stage];
const versionsIn = (locale: string, from: string, to: string) =>
  from === to ? from : fill(labels[locale].range, { from, to });

// The languages whose pages are opened in a browser, each picked by what it
// is: the canonical language, every one that is right to left, every one whose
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

// A small phone, a phone whose reader has set large text, one whose reader has
// doubled it, and a 1280 px laptop window less its scrollbar. `mayBreak` is the
// share of the page's own words that may take more than one line there.
const windows = [
  { width: 320, textSize: '100%', mayBreak: 0 },
  { width: 384, textSize: '125%', mayBreak: 0 },
  { width: 390, textSize: '200%', mayBreak: 1 / 3 },
  { width: 1264, textSize: '100%', mayBreak: 0 },
];
// Runs in the page, on the list or on all a language's page shows. `missed` is
// every word a reader does not see whole and in its place: not drawn, smaller
// than the site's inline code, past an edge of its cell, table, column or
// window, above the first cell of its row, or over a word beside it. `words`
// counts the words of the tables and `broken` is every one on more than one
// line: `pack` for the words of the pack, `page` for the headings, names and
// numbers.
const drawnWords = (columns: Element[]) => {
  const small = 0.8125 * parseFloat(getComputedStyle(document.documentElement).fontSize);
  const drawn = {
    missed: [] as string[],
    words: { page: 0, pack: 0 },
    broken: { page: [] as string[], pack: [] as string[] },
  };
  const range = document.createRange();
  // Heights are compared by their middle: tall letters reach past their own
  // line without touching the next.
  const middle = (box: DOMRect) => (box.top + box.bottom) / 2;
  const within = (part: DOMRect, box: DOMRect) =>
    part.left >= box.left - 1 && part.right <= box.right + 1 && middle(part) > box.top && middle(part) < box.bottom;
  const over = (a: DOMRect, b: DOMRect) =>
    a.left < b.right - 1 && b.left < a.right - 1 && Math.abs(middle(a) - middle(b)) < (a.height + b.height) / 4;
  for (const column of columns) {
    const before: { block: Element; part: DOMRect }[] = [];
    const texts = document.createTreeWalker(column, NodeFilter.SHOW_TEXT);
    while (texts.nextNode()) {
      const node = texts.currentNode as Text;
      if (!node.data.trim()) continue;
      const text = node.parentElement!;
      const block = text.closest('th, td, dt, dd, h2, li, p') ?? column;
      const around = [block, block.closest('table') ?? column, column, document.documentElement].map((el) =>
        el.getBoundingClientRect(),
      );
      const { top } = (block.closest('tr')?.cells[0] ?? block).getBoundingClientRect();
      const legible =
        text.checkVisibility({ opacityProperty: true, visibilityProperty: true }) &&
        parseFloat(getComputedStyle(text).fontSize) >= small;
      for (const { 0: word, index } of node.data.matchAll(/\S+/g)) {
        range.setStart(node, index);
        range.setEnd(node, index + word.length);
        const parts = [...range.getClientRects()];
        const inPlace = parts.every((part) => middle(part) > top && around.every((box) => within(part, box)));
        const covered = parts.some((part) => before.some((other) => other.block !== block && over(part, other.part)));
        if (!legible || !parts.length || !inPlace || covered) drawn.missed.push(word);
        before.push(...parts.map((part) => ({ block, part })));
        if (!block.matches('th, td')) continue;
        const whose = text.closest('.pack-word') ? 'pack' : 'page';
        const lowest = Math.max(...parts.map((part) => part.top));
        drawn.words[whose] += 1;
        if (parts.some((part) => part.bottom <= lowest)) drawn.broken[whose].push(word);
      }
    }
  }
  return drawn;
};

test('the samples cover right-to-left, locale-coded and version-dependent languages', () => {
  expect(index.languages.some((entry) => entry.rtl)).toBe(true);
  expect(index.languages.some((entry) => locales.includes(entry.code) && entry.code !== 'en')).toBe(true);
  expect(index.languages.some((entry) => hasEarlier(languages[entry.code]))).toBe(true);
});

for (const locale of locales) {
  test(`the language list on ${listPath(locale)} shows every language of the package`, async ({ page }) => {
    await page.goto(listPath(locale));
    const l = labels[locale];
    const list = page.locator('.pack-language-list');
    expect(await list.locator('thead th').allInnerTexts()).toEqual([
      l.code,
      l.language,
      l.native,
      l.release,
      l.status,
      l.rtl,
    ]);
    const rows = await list.locator('tbody tr').evaluateAll((trs) =>
      (trs as HTMLTableRowElement[]).map((tr) => ({
        cells: [...tr.cells].map((cell) => cell.innerText.trim()),
        href: tr.querySelector('a')?.getAttribute('href'),
      })),
    );
    expect(rows).toEqual(
      index.languages.map((entry) => ({
        cells: [
          entry.code,
          nameIn(locale, entry),
          entry.native,
          entry.release,
          stageIn(locale, entry),
          entry.rtl ? l.yes : l.no,
        ],
        href: packPath(locale, entry.code),
      })),
    );
  });

  test(`every page under ${prefix(locale)}/reference/language-packs/ shows its language's data`, async ({ page }) => {
    await page.goto(listPath(locale));
    const l = labels[locale];
    for (const entry of index.languages) {
      const path = packPath(locale, entry.code);
      const response = await page.request.get(path);
      expect(response.status(), `no page at ${path}`).toBe(200);
      // Read from the built page as text, so all of them are read in seconds.
      const shown = await page.evaluate((html) => {
        const built = new DOMParser().parseFromString(html, 'text/html');
        const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, ' ').trim();
        return {
          title: text(built.querySelector('h1')),
          needsReview: text(built.querySelector('.pack-needs-review[data-pagefind-ignore]')),
          facts: [...built.querySelectorAll('.pack-fact')].map((fact) => [
            text(fact.querySelector('dt')),
            text(fact.querySelector('dd')),
          ]),
          tables: [...built.querySelectorAll('table.pack-terms')].map((table) => ({
            heading: text(table.previousElementSibling),
            columns: [...table.querySelectorAll('thead th')].map(text),
            // A word is compared as it is, never trimmed or folded.
            rows: [...table.querySelectorAll('tbody tr')].map((tr) => ({
              python: tr.querySelector('th')?.textContent?.trim(),
              word: (tr.querySelector('[data-word] > .pack-word') ?? tr.querySelector('.pack-no-word'))?.textContent,
              from: text(tr.querySelector('td:last-child > bdi')),
              earlier: [...tr.querySelectorAll('.pack-earlier')].map(text),
            })),
          })),
        };
      }, await response.text());

      const name = nameIn(locale, entry);
      const { python_versions, sections } = languages[entry.code];
      expect(shown, path).toEqual({
        title: fill(l.title, { name }),
        needsReview: l.needsReview || undefined,
        facts: [
          [l.release, entry.release],
          [l.status, stageIn(locale, entry)],
          [l.native, entry.native],
          [l.code, entry.code],
          [l.pythonVersions, versionsIn(locale, python_versions[0], python_versions.at(-1)!)],
        ],
        tables: sections.map(({ id, rows }) => ({
          heading: l.sections[id],
          columns: [l.python, name, l.pythonVersions],
          rows: rows.map((row) => ({
            python: row.english,
            word: row.word ?? l.noWord,
            from: `${row.from}+`,
            earlier: (row.earlier ?? []).map(([from, to, word]) => `${versionsIn(locale, from, to)}: ${word}`),
          })),
        })),
      });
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
    const { name, revision } = index.dataset;
    const dataset = page.locator('[data-release-detail="dataset"]');
    await expect(dataset).toHaveCount(1);
    await expect(dataset).toContainText(revision ? `${name} ${revision}` : name);
    await expect(dataset.locator('a')).toHaveAttribute(
      'href',
      `https://huggingface.co/datasets/${name}${revision ? `/tree/${revision}` : ''}`,
    );
  });

  test(`the text of ${listPath(locale)} and the language pages fits a phone and a laptop window`, async ({ page }) => {
    // Every language in four windows: about half a minute, and longer on a busy machine.
    test.setTimeout(180_000);
    // The words are the same in every site language, the headings over them are not.
    const codes = locale === 'en' ? index.languages.map((entry) => entry.code) : sampled;
    const missed: string[] = [];
    const split: string[] = [];
    let packWords = 0;
    let splitPackWords = 0;
    for (const path of [listPath(locale), ...codes.map((code) => packPath(locale, code))]) {
      await page.goto(path);
      await page.evaluate(() => document.fonts.ready);
      for (const { width, textSize, mayBreak } of windows) {
        await page.setViewportSize({ width, height: 800 });
        await page.evaluate((size) => (document.documentElement.style.fontSize = size), textSize);
        const drawn = await page.locator('.pack-list, .pack-page').evaluateAll(drawnWords);
        const { words, broken } = drawn;
        const where = `${path} at ${width} px, text at ${textSize}`;
        expect(words.page, `a table on ${where}`).toBeGreaterThan(0);
        if (drawn.missed.length) missed.push(`${where}: ${drawn.missed.length} words, "${drawn.missed[0]}"`);
        if (broken.page.length > mayBreak * words.page) {
          split.push(`${where}: ${broken.page.length} words, "${broken.page[0]}"`);
        }
        if (mayBreak) continue;
        packWords += words.pack;
        splitPackWords += broken.pack.length;
      }
    }
    expect(missed, 'words a reader does not see whole').toEqual([]);
    expect(split, 'words on more than one line').toEqual([]);
    // A reader types a word of the pack as it stands, so it stays on one line.
    // The longest one in a hundred may break rather than leave the table.
    expect(splitPackWords / packWords, `${splitPackWords} of ${packWords} words on more than one line`).toBeLessThan(0.01);
  });

  for (const code of sampled) {
    const language = languages[code];

    test(`${packPath(locale, code)} names the package and the dataset once, after the tables`, async ({ page }) => {
      await page.goto(packPath(locale, code));

      await expect(page.locator('[data-release-detail]')).toHaveCount(2);
      const order = await page.evaluate(() => {
        const lastTable = [...document.querySelectorAll('table.pack-terms')].at(-1)!;
        const details = document.querySelector('[data-release-detail="package"]')!;
        return lastTable.compareDocumentPosition(details) & Node.DOCUMENT_POSITION_FOLLOWING;
      });
      expect(order, 'the release details follow the tables').toBeTruthy();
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
// language: every page found for each query, and those whose text has the query
// itself as a word, in the order the search lists them.
interface Answer {
  query: string;
  found: string[];
  having: string[];
}
const asWord = (query: string) =>
  `(?<![\\p{L}\\p{M}\\p{N}_])${query.replace(/[\\^$.*+?()[\]{}|]/g, '\\$&')}(?![\\p{L}\\p{M}\\p{N}_])`;
const hasWord = (text: string, query: string) => new RegExp(asWord(query), 'iu').test(text);
const isPack = (url: string) => url.includes('/reference/language-packs/');
const search = (page: Page, queries: string[]) =>
  page.evaluate(
    async (asked) => {
      const pagefind = await import(/* @vite-ignore */ `${location.origin}/pagefind/pagefind.js`);
      const answers: Answer[] = [];
      for (const { query, word } of asked) {
        const { results } = await pagefind.search(query);
        const pages: { url: string; content: string }[] = await Promise.all(
          results.map((result: any) => result.data()),
        );
        const itself = new RegExp(word, 'iu');
        const having = pages.filter(({ content }) => itself.test(content)).map(({ url }) => url);
        answers.push({ query, found: pages.map(({ url }) => url), having });
      }
      return answers;
    },
    queries.map((query) => ({ query, word: asWord(query) })),
  );

const names = languages[index.canonical_language].sections.flatMap((section) =>
  section.rows.map((row) => row.english),
);
// What a language's page has of its own: its code and its words.
const ownWords = ({ code, sections }: Language) => [
  code,
  ...sections.flatMap(({ rows }) =>
    rows.flatMap((row) => [row.word ?? '', ...(row.earlier ?? []).map(([, , word]) => word)]),
  ),
];

for (const locale of locales) {
  test(`a search for a Python name on ${listPath(locale)} finds a guide that has it before any language's page`, async ({ page }) => {
    await page.goto(listPath(locale));
    const answers = await search(page, names);
    expect(answers.some(({ found: [first] }) => first && !isPack(first)), 'no guide has any of the names').toBe(true);
    const buried = answers.filter(({ found: [first], having }) => first && isPack(first) && !having.every(isPack));
    expect(buried, "a guide that has the name comes after a language's page").toEqual([]);
  });

  test(`a search for a Python name on ${listPath(locale)} finds the languages whose own words have it`, async ({ page }) => {
    await page.goto(listPath(locale));
    // A word of the labels ("in" of "Built-in functions") is on every language's page.
    const shared = JSON.stringify(Object.values(labels[locale]));
    const asked = names.filter((name) => !hasWord(shared, name));
    const answers = await search(page, asked);
    const wrong = answers.flatMap(({ query, having }) => {
      const pages = index.languages
        .filter(({ code }) => ownWords(languages[code]).some((word) => hasWord(word, query)))
        .map(({ code }) => packPath(locale, code));
      const extra = having.filter((url) => isPack(url) && !pages.includes(url));
      const missing = pages.filter((url) => !having.includes(url));
      return extra.length || missing.length
        ? [`${query}: ${extra.length} without it ${extra[0] ?? ''}, ${missing.length} not found ${missing[0] ?? ''}`]
        : [];
    });
    expect(wrong).toEqual([]);
  });

  test(`a search for a language on ${listPath(locale)} finds its page first`, async ({ page }) => {
    await page.goto(listPath(locale));
    // Each language by the name this page gives it.
    const listed = await page.locator('.pack-language-list tbody tr a').evaluateAll((links) =>
      links.map((link) => ({ name: link.textContent!.trim(), page: link.getAttribute('href') })),
    );
    expect(listed).toHaveLength(index.languages.length);
    const answers = await search(page, listed.map((row) => row.name));
    expect(answers.map(({ query, found }) => ({ name: query, page: found[0] }))).toEqual(listed);
  });

  test(`a search for a word of a pack on ${listPath(locale)} finds its language's page`, async ({ page }) => {
    await page.goto(listPath(locale));
    // The first word of every pack, and every word one had for an earlier Python.
    const asked = Object.values(languages).flatMap(({ code, sections }) => {
      const rows = sections.flatMap((section) => section.rows);
      const first = rows.find((row) => row.word !== null)!.word!;
      const earlier = rows.flatMap((row) => (row.earlier ?? []).map(([, , word]) => word));
      return [first, ...earlier].map((word) => ({ word, page: packPath(locale, code) }));
    });
    const answers = await search(page, asked.map(({ word }) => word));
    expect(asked.filter((ask, i) => !answers[i].found.includes(ask.page))).toEqual([]);
  });
}

// The labels say what each table holds, so a page is checked against the names
// a reader expects under each heading, not against the labels again.
const headings: Record<string, string[]> = {
  en: ['Keywords', 'Built-in functions', 'Exceptions', 'Conventional names'],
  es: ['Palabras clave', 'Funciones integradas', 'Excepciones', 'Nombres convencionales'],
  ar: ['الكلمات المفتاحية', 'الدوال المضمنة', 'الاستثناءات', 'الأسماء المتعارف عليها'],
};
const announced = [['if', 'import'], ['len', 'print'], ['KeyError', 'ValueError'], ['cls', 'self']];
for (const locale of locales) {
  test(`each heading of ${packPath(locale, index.canonical_language)} stands over the names it announces`, async ({ page }) => {
    await page.goto(packPath(locale, index.canonical_language));
    const under = await page.locator('table.pack-terms').evaluateAll((tables) =>
      tables.map((table) => [
        table.previousElementSibling?.textContent,
        [...table.querySelectorAll('tbody th')].map((th) => th.textContent?.trim()),
      ]),
    );
    expect(under).toEqual(announced.map((names, i) => [headings[locale]?.[i], expect.arrayContaining(names)]));
  });
}

for (const locale of locales) {
  test(`the counts in the text of ${listPath(locale)} are the package's`, async ({ page }) => {
    await page.goto(listPath(locale));
    const canonical = languages[index.canonical_language];
    const count = (id: string) =>
      canonical.sections.find((section) => section.id === id)!.rows.filter((row) => row.word !== null).length;
    // Every site language gives the four numbers in this order.
    const intro = await page.locator('.sl-markdown-content > p').first().innerText();
    expect(intro.match(/\d+/g)?.map(Number)).toEqual([
      index.languages.length,
      count('keywords'),
      count('builtins'),
      count('exceptions'),
    ]);
  });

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
