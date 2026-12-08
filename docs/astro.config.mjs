// @ts-check
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import vercel from '@astrojs/vercel';
import starlightOpenAPI, { createOpenAPISidebarGroup } from 'starlight-openapi';
import { readFileSync } from 'node:fs';
import { legesherSnippets } from './integrations/legesher-snippets.mjs';
import { ACCOUNT_MARKER_SCRIPT } from './src/account/marker-script.mjs';

// Codes with a snippet variant, from the committed artifact the picker also reads.
const snippetLangs = JSON.parse(
	readFileSync(new URL('./generated/snippet-langs.json', import.meta.url), 'utf-8'),
).map((/** @type {{ code: string }} */ l) => l.code);

// The Legesher Bridge API reference: pages generated at build time from the
// OpenAPI document, which is also served as-is at /api/openapi.json. The
// document is copied in from the API's repository, never edited here.
const apiReferenceGroup = createOpenAPISidebarGroup();

// https://astro.build/config
export default defineConfig({
	site: 'https://docs.legesher.io',
	output: 'static',
	adapter: vercel(),
	// Astro 7's default ('jsx') drops the whitespace between inline elements,
	// which puts each sidebar badge flush against its label. `true` collapses
	// that whitespace to one space instead, as Astro 6 did.
	compressHTML: true,
	integrations: [
		legesherSnippets(),
		starlight({
			title: 'Legesher Documentation',
			plugins: [
				starlightOpenAPI([
					{
						base: 'api/reference',
						schema: './public/api/openapi.json',
						sidebar: { label: 'Endpoint reference', group: apiReferenceGroup },
					},
				]),
			],
			customCss: ['./src/styles/custom.css'],
			components: {
				PageTitle: './src/components/PageTitle.astro',
				Sidebar: './src/components/Sidebar.astro',
				SocialIcons: './src/components/SocialIcons.astro',
			},
			head: [
				{
					// The code language starts as the reader's stored pick, else the
					// page language (<html lang>), else English. A stored or page
					// language with no snippet variant falls through to the next.
					tag: 'script',
					content: `(()=>{var k=${JSON.stringify(snippetLangs)},d=document.documentElement,l=null;try{l=localStorage.getItem('legesher-snippet-lang');}catch(e){}if(k.indexOf(l)<0)l=(d.lang||'en').split('-')[0].toLowerCase();if(k.indexOf(l)<0)l='en';if(l!=='en')d.dataset.snippetLang=l;})();`,
				},
				{
					// Shows "Your account" in place of "Create an account" for a reader who
					// is signed in at app.legesher.io. See src/account/marker-script.mjs.
					tag: 'script',
					content: ACCOUNT_MARKER_SCRIPT,
				},
			],
			logo: {
				src: './src/assets/Peggy-Headshot.svg',
				alt: 'Legesher',
			},
			social: [
				{ icon: 'github', label: 'GitHub', href: 'https://github.com/legesher/legesher' },
			],
			locales: {
				root: { label: 'English', lang: 'en' },
				es: { label: 'Español', lang: 'es' },
				ar: { label: 'العربية', lang: 'ar', dir: 'rtl' },
			},
			sidebar: [
				{
					label: 'Getting Started',
					translations: { es: 'Primeros pasos', ar: 'البدء' },
					items: [
						{
							label: 'Why Legesher?',
							translations: { es: '¿Por qué Legesher?', ar: 'لماذا Legesher؟' },
							slug: 'why-legesher',
						},
						{
							label: 'Getting started',
							translations: { es: 'Empieza aquí', ar: 'ابدأ هنا' },
							slug: 'getting-started',
						},
						{ label: 'Onboarding', slug: 'onboarding' },
						{
							label: 'Playground',
							translations: { es: 'Zona de pruebas', ar: 'ساحة التجريب' },
							slug: 'playground',
						},
					],
				},
				{
					label: 'Tutorials',
					translations: { es: 'Tutoriales', ar: 'دروس تطبيقية' },
					items: [
						{
							label: 'Recipe book in Arabic',
							translations: { es: 'Recetario en árabe', ar: 'كتاب وصفات بالعربية' },
							slug: 'tutorials/recipe-book-arabic',
						},
						{
							label: 'Quiz in Bengali',
							translations: { es: 'Juego de preguntas en bengalí', ar: 'مسابقة أسئلة بالبنغالية' },
							slug: 'tutorials/quiz-bengali',
						},
						{
							label: 'Shopping list in Spanish',
							translations: { es: 'Lista de la compra en español', ar: 'قائمة مشتريات بالإسبانية' },
							slug: 'tutorials/shopping-list-spanish',
						},
						{
							label: 'Class timetable in Chinese',
							translations: { es: 'Horario de clases en chino', ar: 'جدول حصص بالصينية' },
							slug: 'tutorials/timetable-chinese',
						},
						{
							label: 'Market prices in Swahili',
							translations: { es: 'Precios del mercado en suajili', ar: 'أسعار السوق بالسواحيلية' },
							slug: 'tutorials/market-prices-swahili',
						},
					],
				},
				{
					label: 'Bridge API',
					items: [
						{ label: 'Overview and first request', slug: 'api' },
						{ label: 'Keys and sign-in', slug: 'api/keys' },
						{ label: 'Errors and limits', slug: 'api/errors-and-limits' },
						{ label: 'Languages', slug: 'api/languages' },
						{ label: 'Versioning', slug: 'api/versioning' },
						apiReferenceGroup,
					],
				},
				{
					label: 'Reference',
					translations: { es: 'Referencia', ar: 'المرجع' },
					items: [
						{
							label: 'Supported Languages',
							translations: { es: 'Idiomas compatibles', ar: 'اللغات المدعومة' },
							slug: 'reference/supported-languages',
						},
					],
				},
			],
		}),
	],
});
