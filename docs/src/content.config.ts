import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';

export const collections = {
	docs: defineCollection({
		loader: docsLoader(),
		schema: docsSchema({
			extend: z.object({
				// Shows the Legesher mark above a centered page title (src/components/PageTitle.astro).
				titleMark: z.boolean().optional(),
			}),
		}),
	}),
};
