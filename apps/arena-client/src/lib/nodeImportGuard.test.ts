import { test } from 'node:test';
import assert from 'node:assert/strict';

import { build, type Plugin } from 'vite';

import { failOnNodeImport, isNodeImportWarning } from './nodeImportGuard';

/**
 * Tests for the D-14401 build guard. The last two run a real (tiny, in-memory)
 * Vite production build, so a Vite release that rewords its warning fails here
 * instead of silently switching the guard off.
 */

const ENTRY_ID = 'virtual:guard-entry.js';

/**
 * Serves one in-memory module as the build's entry.
 *
 * @param entrySource - The entry module's source.
 * @returns The Vite plugin.
 */
function serveEntryPlugin(entrySource: string): Plugin {
  return {
    name: 'guard-test-entry',
    enforce: 'pre',
    resolveId(source) {
      if (source === ENTRY_ID) {
        return ENTRY_ID;
      }
      return null;
    },
    load(id) {
      if (id === ENTRY_ID) {
        return entrySource;
      }
      return null;
    },
  };
}

/**
 * Runs a production build of one in-memory module with the guard attached.
 *
 * @param entrySource - The entry module's source.
 */
async function buildWithGuard(entrySource: string): Promise<void> {
  await build({
    configFile: false,
    logLevel: 'silent',
    plugins: [serveEntryPlugin(entrySource)],
    build: {
      write: false,
      rollupOptions: {
        input: ENTRY_ID,
        onwarn(warning) {
          failOnNodeImport(warning);
        },
      },
    },
  });
}

test('isNodeImportWarning — matches the warning Vite emits for an externalized node: module', () => {
  assert.equal(
    isNodeImportWarning({
      message:
        '[plugin vite:resolve] Module "node:fs" has been externalized for browser ' +
        'compatibility, imported by "C:/repo/src/main.ts".',
    }),
    true,
  );
});

test('isNodeImportWarning — matches a Rollup unresolved node: import', () => {
  assert.equal(
    isNodeImportWarning({
      code: 'UNRESOLVED_IMPORT',
      exporter: 'node:path',
      message: 'Could not resolve "node:path" from "src/main.ts"',
    }),
    true,
  );
});

test('isNodeImportWarning — ignores warnings that are not about node: imports', () => {
  assert.equal(
    isNodeImportWarning({
      code: 'UNRESOLVED_IMPORT',
      exporter: 'some-package',
      message: 'Could not resolve "some-package" from "src/main.ts"',
    }),
    false,
  );
  assert.equal(
    isNodeImportWarning({ code: 'CIRCULAR_DEPENDENCY', message: 'Circular dependency: a.ts -> b.ts' }),
    false,
  );
  assert.equal(isNodeImportWarning({}), false);
});

test('a real Vite build that reaches a node: import fails with the Boundary Leakage error', async () => {
  await assert.rejects(
    buildWithGuard("import fileSystem from 'node:fs'; console.log(fileSystem);"),
    /Boundary Leakage detected \(D-14401\)/,
  );
});

test('a real Vite build with no node: import passes the guard', async () => {
  await assert.doesNotReject(buildWithGuard("console.log('no node imports here');"));
});
