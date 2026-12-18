/* The page's engine, on contents built here, so the three-step rule is checked
   rather than assumed. Run with: node tests/test_dupes_js.js */
'use strict';

const assert = require('assert');
const path = require('path');

const engine = require(path.join(__dirname, '..', 'docs', 'dupes.js'));

let checks = 0;
function is(actual, want, message) {
  assert.deepStrictEqual(actual, want, message);
  checks += 1;
}

/* A file already in memory, the way the engine sees a File from the picker. */
function item(name, text) {
  const bytes = new TextEncoder().encode(text);
  return { name, size: bytes.length, bytes };
}

/* A File the engine has to read a range at a time, counting the bytes it asks for,
   so the claim that only the ends are read can be measured rather than believed. */
function handle(name, size, filler, tally) {
  const make = (length) => ({
    arrayBuffer: async () => {
      tally.bytes += length;
      return new Uint8Array(length).fill(filler);
    },
  });
  return {
    name,
    size,
    file: {
      slice: (start, end) => make(Math.max(0, Math.min(end, size) - start)),
      arrayBuffer: async () => {
        tally.bytes += size;
        return new Uint8Array(size).fill(filler);
      },
    },
  };
}

async function main() {
  const same = await engine.findDuplicates([item('a.jpg', 'same photo'), item('sub/b.jpg', 'same photo')]);
  is(same.groups.length, 1, 'the same content under two names is one group');
  is(same.groups[0].map((entry) => entry.name).sort(), ['a.jpg', 'sub/b.jpg'], 'both files are in it');
  is(same.wasted, 10, 'the wasted bytes are the extra copies');
  is(same.counters.partialHashes, 2, 'two cheap hashes');
  is(same.counters.fullHashes, 0, 'a file smaller than both ends was read once, so the cheap hash is the full one');

  const different = await engine.findDuplicates([item('a.jpg', 'AAAA'), item('b.jpg', 'BBBB')]);
  is(different.groups.length, 0, 'the same size with different content is not a duplicate');
  is(different.counters.fullHashes, 0, 'and the full hash is never computed');

  const head = 'x'.repeat(8192);
  const tails = await engine.findDuplicates([item('a.bin', head + 'one'), item('b.bin', head + 'two')]);
  is(tails.groups.length, 0, 'a shared prefix with different ends is not a duplicate');
  is(tails.counters.fullHashes, 0, 'the ends already differ, so the full hash never runs');

  const unique = [];
  for (let index = 0; index < 30; index += 1) unique.push(item('file' + index + '.bin', 'y'.repeat(index + 1)));
  unique.push(item('copy-of-one', 'y'));
  const big = await engine.findDuplicates(unique);
  is(big.counters.files, 31, 'thirty one files');
  is(big.counters.pairsIfCompared, 465, 'comparing every pair would be 465 comparisons');
  is(big.counters.fullHashes <= 4, true, 'only a handful of full reads were needed');
  is(big.groups.length, 1, 'exactly one duplicate group');

  const empty = await engine.findDuplicates([item('e1', ''), item('e2', '')]);
  is(empty.groups.length, 1, 'two empty files are the same file, and the page says so');

  /* The memory claim: a pair of 100 KB files that differ only at the ends costs two
     reads of the ends and nothing else, not two reads of 100 KB. */
  const apart = { bytes: 0 };
  const apartPair = await engine.findDuplicates([
    handle('a.mov', 100 * 1024, 7, apart),
    handle('b.mov', 100 * 1024, 9, apart),
  ]);
  is(apartPair.groups.length, 0, 'different ends, different files');
  is(apartPair.counters.fullHashes, 0, 'no whole file was read');
  is(apart.bytes, 4 * engine.EDGE, 'only the two ends of each file were read');

  /* The same pair, identical: now the whole file is read, because the ends agreed. */
  const alike = { bytes: 0 };
  const alikePair = await engine.findDuplicates([
    handle('a.mov', 100 * 1024, 7, alike),
    handle('b.mov', 100 * 1024, 7, alike),
  ]);
  is(alikePair.groups.length, 1, 'identical files are one group');
  is(alikePair.counters.fullHashes, 2, 'two whole files read to confirm it');
  is(alike.bytes, 4 * engine.EDGE + 2 * 100 * 1024, 'the ends, then the whole of each');

  /* A file too big to pull into a tab is reported, not silently confirmed. */
  const huge = { bytes: 0 };
  const hugePair = await engine.findDuplicates([
    handle('film-1.mp4', 300 * 1024 * 1024, 3, huge),
    handle('film-2.mp4', 300 * 1024 * 1024, 3, huge),
  ]);
  is(hugePair.groups.length, 0, 'nothing is claimed about files the page will not read');
  is(hugePair.skipped.map((entry) => entry.code), ['tooBig', 'tooBig'], 'both are reported as too big');
  is(huge.bytes, 4 * engine.EDGE, 'and neither whole file was read');

  console.log('browser engine: ' + checks + ' checks passed');
}

main().catch((problem) => {
  console.error(problem);
  process.exit(1);
});
