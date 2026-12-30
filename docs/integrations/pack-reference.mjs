import { cpSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// Puts the pack reference data (index.json, languages/<code>.json) into Astro's
// codegen dir, where src/pack-reference/data.ts imports it.
//
// The data describes the published `legesher-packs` package, never the pack
// tree in this repository: scripts/generate_pack_reference.py reads it from the
// package installed in a Python interpreter.
//
// Default: COPY the data committed under docs/pack-reference/. This is pure
// Node, so the build runs in a Node-only build image. A test in
// scripts/tests/ fails when the committed data differs from what the pinned
// package (scripts/requirements.txt) generates.
//
// LEGESHER_GENERATE_PACK_REFERENCE=1: GENERATE the data as part of this build,
// straight into the codegen dir, from the `legesher-packs` installed in the
// interpreter LEGESHER_PYTHON names (default python3). The committed copy is
// not read or written.
export function packReference() {
  return {
    name: 'pack-reference',
    hooks: {
      'astro:config:setup': ({ createCodegenDir, logger }) => {
        const outDir = fileURLToPath(createCodegenDir());
        const committed = fileURLToPath(new URL('../pack-reference/', import.meta.url));

        // A language the package no longer carries must not survive from an
        // earlier build.
        rmSync(outDir, { recursive: true, force: true });
        mkdirSync(outDir, { recursive: true });

        if (process.env.LEGESHER_GENERATE_PACK_REFERENCE) {
          const script = fileURLToPath(
            new URL('../scripts/generate_pack_reference.py', import.meta.url),
          );
          const python = process.env.LEGESHER_PYTHON ?? 'python3';
          logger.info(`generating pack reference data from the installed legesher-packs → ${outDir}`);
          try {
            execFileSync(python, [script, '--out', outDir], { stdio: 'inherit' });
          } catch (err) {
            // ENOENT means the interpreter itself is missing. Any other failure
            // means the generator ran and refused; its message is already on
            // stderr via stdio: 'inherit'.
            throw new Error(
              err.code === 'ENOENT'
                ? `Could not run "${python}" to generate the pack reference data. Point ` +
                    'LEGESHER_PYTHON at a Python 3.10+ interpreter with ' +
                    'docs/scripts/requirements.txt installed, or unset ' +
                    'LEGESHER_GENERATE_PACK_REFERENCE to copy the committed docs/pack-reference/.'
                : 'Pack reference generation failed: see the generator error above. Install ' +
                    'docs/scripts/requirements.txt into the interpreter LEGESHER_PYTHON names, or ' +
                    'unset LEGESHER_GENERATE_PACK_REFERENCE to copy the committed ' +
                    'docs/pack-reference/.',
              { cause: err },
            );
          }
          return;
        }

        if (!existsSync(committed)) {
          throw new Error(
            'docs/pack-reference/ is missing: the docs build reads the pack reference data ' +
              'from there. Run `make generate-pack-reference` and commit it, or set ' +
              'LEGESHER_GENERATE_PACK_REFERENCE=1 to generate it as part of the build.',
          );
        }

        logger.info(`copying pack reference data → ${outDir}`);
        cpSync(committed, outDir, { recursive: true });
      },
    },
  };
}
