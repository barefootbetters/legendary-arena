/**
 * nodeImportGuard.ts — fails the production build when a `node:*` import
 * reaches the browser bundle (D-14401, the "Boundary Leakage" failure class).
 *
 * `vite.config.ts` calls this from its `onwarn` handler. It lives here rather
 * than in the config so the tests can run it against the warnings Vite and
 * Rollup really emit: the first version matched wording neither tool uses, so
 * it never fired. Build-time only; nothing in the app imports it.
 */

/** The parts of a Rollup warning the guard reads. */
export interface BuildWarning {
  readonly code?: string | undefined;
  readonly message?: string | undefined;
  /** The import specifier, on Rollup's `UNRESOLVED_IMPORT` warnings. */
  readonly exporter?: string | undefined;
}

// why: in a production build Vite swaps a Node built-in for an empty module and
// only warns: `Module "node:fs" has been externalized for browser
// compatibility, imported by "..."`. The module name comes before the verb.
const EXTERNALIZED_NODE_MODULE_PATTERN = /"node:[^"]*" has been externalized/;

/**
 * Says whether a build warning means a `node:*` import reached the bundle.
 *
 * @param warning - The warning Rollup passed to `onwarn`.
 * @returns True when the warning reports a `node:*` import.
 */
export function isNodeImportWarning(warning: BuildWarning): boolean {
  const message = warning.message ?? '';
  const specifier = warning.exporter ?? '';
  if (warning.code === 'UNRESOLVED_IMPORT' && specifier.startsWith('node:')) {
    return true;
  }
  if (message.includes('__vite-browser-external')) {
    return true;
  }
  return EXTERNALIZED_NODE_MODULE_PATTERN.test(message);
}

/**
 * Throws when a build warning reports a `node:*` import, which fails the build.
 *
 * @param warning - The warning Rollup passed to `onwarn`.
 * @throws When the warning reports a `node:*` import.
 */
export function failOnNodeImport(warning: BuildWarning): void {
  if (!isNodeImportWarning(warning)) {
    return;
  }
  throw new Error(
    'Boundary Leakage detected (D-14401): arena-client production build ' +
    'tried to bundle a `node:*` import. The Runtime-Safe Engine Surface ' +
    '(`@legendary-arena/game-engine`) must not transitively reach Node-IO ' +
    'modules. If a new Node-IO surface was added to the engine, author it ' +
    'under `packages/game-engine/src/setup-tooling/` and consume it via ' +
    '`@legendary-arena/game-engine/setup` from server / CLI code only. ' +
    `Original Rollup warning: code=${warning.code ?? 'n/a'} ` +
    `specifier=${warning.exporter ?? 'n/a'} message=${warning.message ?? 'n/a'}`,
  );
}
