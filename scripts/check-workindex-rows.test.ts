/**
 * Tests for the local WORK_INDEX row-pattern check (WP-455 / EC-490).
 *
 * The pure helpers are data-injected — every case passes strings in, so the
 * test needs no file I/O and never runs the check's `main()` (which is guarded
 * behind `isRunDirectly()`). Covers: the script's own canonical pattern (copied
 * from the dashboard generator when the dashboard left this repo, bb-studio-dashboard
 * WP-011) parses a canonical row with its groups; a conforming body yields no
 * offenders; the exact WP-453 `Drafted …; not yet executed` regression is
 * flagged; and a prose line that merely mentions a WP is not flagged.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  WORK_INDEX_ROW_PATTERN,
  findUnparsedWpRows,
} from './check-workindex-rows.mjs';

// The generator's declaration as it read when the dashboard left this repo:
// the script's copy must be the same regex, character for character.
const GENERATOR_PATTERN_SOURCE =
  '^- \\[(x| )\\] WP-(\\d{3}) — (.+?)\\s+\\*\\*(Draft|Done|Ready|Blocked)(?:\\*\\* | )(\\d{4}-\\d{2}-\\d{2})?';

test('WORK_INDEX_ROW_PATTERN is the generator pattern, verbatim, and keeps its groups', () => {
  assert.equal(WORK_INDEX_ROW_PATTERN.source, GENERATOR_PATTERN_SOURCE);
  // A canonical inside-bold-date row parses, and the capture groups are intact.
  const match = WORK_INDEX_ROW_PATTERN.exec(
    '- [x] WP-328 — Turn.Step.Action Log Numbering (Game Engine) — **Done 2026-07-08** (EC-358 impl).',
  );
  assert.notEqual(match, null);
  assert.equal(match?.[2], '328', 'group 2 = WP number');
  assert.equal(match?.[4], 'Done', 'group 4 = status');
  assert.equal(match?.[5], '2026-07-08', 'group 5 = date');
});

test('findUnparsedWpRows returns no offenders for a fully conforming body', () => {
  const pattern = WORK_INDEX_ROW_PATTERN;
  const content = [
    '# WORK_INDEX',
    '- [x] WP-215 — Hero Rescue (Engine). **Done** 2026-06-05 (EC-241 impl).',
    '- [x] WP-328 — Log Numbering (Engine) — **Done 2026-07-08** (EC-358 impl).',
    '- [ ] WP-455 — Local WORK_INDEX Row-Pattern Check — **Draft 2026-07-29** (EC-490).',
  ].join('\r\n');
  assert.deepEqual(findUnparsedWpRows(content, pattern), []);
});

test('findUnparsedWpRows flags the WP-453 Drafted-row regression', () => {
  const pattern = WORK_INDEX_ROW_PATTERN;
  const badRow =
    '- [ ] WP-453 — Gauntlet Loadout Qualification Guard — **Drafted 2026-07-29; not yet executed** (EC-488).';
  const content = ['# WORK_INDEX', badRow].join('\r\n');
  const offenders = findUnparsedWpRows(content, pattern);
  assert.equal(offenders.length, 1, 'the drifted row must be flagged');
  assert.ok(
    offenders[0]?.startsWith('- [ ] WP-453 — Gauntlet Loadout Qualification Guard'),
    'the offender is the WP-453 row',
  );
});

test('findUnparsedWpRows does not flag prose that merely mentions a WP', () => {
  const pattern = WORK_INDEX_ROW_PATTERN;
  const content = [
    'This paragraph discusses WP-100 and the **Done** milestone in prose.',
    '### WP-328 / EC-358 Executed — a STATUS.md heading, not a WORK_INDEX row.',
  ].join('\r\n');
  assert.deepEqual(findUnparsedWpRows(content, pattern), []);
});
