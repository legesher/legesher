// The pack reference data the pages are built from: what the installed
// `legesher-packs` holds, written by scripts/generate_pack_reference.py and
// copied into Astro's codegen dir by integrations/pack-reference.mjs.
//
// Bundled at build time via static imports: import.meta.url is not
// source-relative once Astro prerenders from dist/.prerender/, so runtime fs
// reads break there.
import index from '../../.astro/integrations/pack-reference/index.json';
import labels from './labels.json';
import languageNames from './language-names.json';

export interface PackIndexEntry {
	code: string;
	bcp47: string;
	name: string;
	native: string;
	rtl: boolean;
	deprecated: boolean;
	stage: string;
	release: string;
	python_versions: [string, string];
	terms: Record<string, number>;
}

export interface PackRow {
	term: string;
	english: string;
	word: string | null;
	from: string;
	earlier?: [string, string, string][];
	inherited_from?: string;
}

export interface PackLanguage extends Omit<PackIndexEntry, 'python_versions' | 'terms'> {
	python: string;
	python_versions: string[];
	sections: { id: string; rows: PackRow[] }[];
}

export interface PackIndex {
	package: { name: string; version: string };
	dataset: { name: string; revision: string | null };
	target: string;
	canonical_language: string;
	languages: PackIndexEntry[];
}

export type PackLabels = (typeof labels)['en'];

export const packIndex = index as unknown as PackIndex;

const languageFiles = import.meta.glob<PackLanguage>(
	'../../.astro/integrations/pack-reference/languages/*.json',
	{ eager: true, import: 'default' },
);

/** One language's tables. Throws for a code the package does not carry. */
export function packLanguage(code: string): PackLanguage {
	const language = languageFiles[`../../.astro/integrations/pack-reference/languages/${code}.json`];
	if (!language) throw new Error(`The pack reference data has no language "${code}".`);
	return language;
}

/** The site locales the pack pages are built in; English is the root locale. */
export const packPageLocales = Object.keys(labels);

/** The labels for a page language. A locale without labels fails the build. */
export function packLabels(pageLang: string): PackLabels {
	const lang = pageLang.split('-')[0].toLowerCase();
	const found = (labels as Record<string, PackLabels>)[lang];
	if (!found) {
		throw new Error(
			`No pack reference labels for the "${lang}" locale. Add them to src/pack-reference/labels.json.`,
		);
	}
	return found;
}

/**
 * A language's name in the page language: the registry's English name on
 * English pages, the site's own translation where it has one, and the
 * platform's name for the language after that.
 */
export function languageName(entry: { code: string; bcp47: string; name: string }, pageLang: string): string {
	const lang = pageLang.split('-')[0].toLowerCase();
	if (lang === 'en') return entry.name;
	const own = (languageNames as Record<string, Record<string, string>>)[lang]?.[entry.code];
	if (own) return own;
	try {
		const platform = new Intl.DisplayNames([lang], { type: 'language', fallback: 'none' }).of(
			new Intl.Locale(entry.bcp47).language,
		);
		if (platform) return platform.charAt(0).toLocaleUpperCase(lang) + platform.slice(1);
	} catch {
		// An unknown locale or tag: the registry's name is the fallback.
	}
	return entry.name;
}

/** A stage's label; a pack the registry marks deprecated reads as deprecated. */
export function stageLabel(entry: { stage: string; deprecated: boolean }, l: PackLabels): string {
	const key = entry.deprecated ? 'deprecated' : entry.stage;
	const found = (l.stages as Record<string, string>)[key];
	if (!found) {
		throw new Error(`No label for the pack stage "${key}". Add it to src/pack-reference/labels.json.`);
	}
	return found;
}

/**
 * The last path segment of a language's page: `<target>-<code>`, as in
 * `python-ar`. Never the bare code: a path segment that equals a site locale
 * (`ar`, `es`) makes Astro treat the page as that locale's.
 */
export function packPageSlug(code: string): string {
	return `${packIndex.target}-${code}`;
}

/** The path of a language's page under a locale (none for the root locale). */
export function packPagePath(locale: string | undefined, code: string): string {
	return `${locale ? `/${locale}` : ''}/reference/language-packs/${packPageSlug(code)}/`;
}

const canonical = packIndex.languages.find((l) => l.code === packIndex.canonical_language);
if (!canonical) {
	throw new Error(
		`The pack reference data has no "${packIndex.canonical_language}" pack to count terms from.`,
	);
}
const compareVersions = (a: string, b: string) =>
	a.localeCompare(b, 'en', { numeric: true });

/**
 * What the prose pages state, so a sentence never outlives the release it
 * describes. The Python range is the one every pack covers, because the
 * sentence is about all of them.
 */
export const packTotals = {
	languages: packIndex.languages.length,
	keywords: canonical.terms.keywords,
	builtins: canonical.terms.builtins,
	exceptions: canonical.terms.exceptions,
	pythonMin: packIndex.languages.map((l) => l.python_versions[0]).sort(compareVersions).at(-1),
	pythonMax: packIndex.languages.map((l) => l.python_versions[1]).sort(compareVersions)[0],
};

export const packLinks = {
	package: `https://pypi.org/project/${packIndex.package.name}/${packIndex.package.version}/`,
	dataset: packIndex.dataset.revision
		? `https://huggingface.co/datasets/${packIndex.dataset.name}/tree/${packIndex.dataset.revision}`
		: `https://huggingface.co/datasets/${packIndex.dataset.name}`,
};
