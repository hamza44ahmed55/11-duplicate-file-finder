/* The page's engine: the same three-step fingerprint as the Python package.

   Size first, then a hash of the two ends of the file, then the whole file, and
   only for the files that survived the cheaper steps. The counters come back with
   the groups so the page can show how many full reads it needed, against what
   comparing every pair would have cost.

   The files are held as File handles and read a range at a time, so picking a
   folder of videos does not pull all of it into memory: the ends of every file are
   read, and the whole of a file only when its ends already match another one. */
'use strict';

const EDGE = 4096;
const MAX_FULL_READ = 200 * 1024 * 1024;   // the page will not pull a whole file bigger than this

async function digest(bytes) {
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(hash)).map((b) => b.toString(16).padStart(2, '0')).join('');
}

/* One file, held either as a File from the picker or as bytes in memory in a test.
   Only the range asked for is read. */
async function readRange(item, start, end) {
  if (item.bytes) return item.bytes.subarray(start, end === undefined ? item.bytes.length : end);
  const blob = end === undefined ? item.file : item.file.slice(start, end);
  return new Uint8Array(await blob.arrayBuffer());
}

/* The cheap fingerprint: the two ends of the file, and nothing else. A file no
   bigger than both ends together is read whole here, so this hash already covers
   every byte of it and is also its full hash. */
async function edgeDigest(item) {
  if (item.size <= EDGE * 2) return digest(await readRange(item));
  const both = new Uint8Array(EDGE * 2);
  both.set(await readRange(item, 0, EDGE), 0);
  both.set(await readRange(item, item.size - EDGE, item.size), EDGE);
  return digest(both);
}

/* items: [{ name, size, file }] or [{ name, size, bytes }] ->
   { groups, counters, wasted, skipped }. */
async function findDuplicates(items) {
  const counters = { files: items.length, sizeGroups: 0, partialHashes: 0, fullHashes: 0 };
  counters.pairsIfCompared = (counters.files * (counters.files - 1)) / 2;
  const skipped = [];

  const bySize = new Map();
  items.forEach((item) => {
    if (!bySize.has(item.size)) bySize.set(item.size, []);
    bySize.get(item.size).push(item);
  });

  const groups = [];
  for (const [size, sameSize] of bySize) {
    if (sameSize.length < 2) continue;      // unique by size: never read
    counters.sizeGroups += 1;
    const edgePrints = new Map();
    const byEdge = new Map();
    for (const item of sameSize) {
      let print;
      try {
        print = await edgeDigest(item);
      } catch (problem) {
        skipped.push({ name: item.name, code: 'unreadable' });
        continue;
      }
      counters.partialHashes += 1;
      edgePrints.set(item, print);
      if (!byEdge.has(print)) byEdge.set(print, []);
      byEdge.get(print).push(item);
    }
    for (const [, sameEdges] of byEdge) {
      if (sameEdges.length < 2) continue;
      const byFull = new Map();
      for (const item of sameEdges) {
        let print;
        if (size <= EDGE * 2) {
          print = edgePrints.get(item);     // every byte was already read: same hash
        } else {
          if (size > MAX_FULL_READ) {
            skipped.push({ name: item.name, code: 'tooBig' });
            continue;
          }
          try {
            print = await digest(await readRange(item));
          } catch (problem) {
            skipped.push({ name: item.name, code: 'unreadable' });
            continue;
          }
          counters.fullHashes += 1;
        }
        if (!byFull.has(print)) byFull.set(print, []);
        byFull.get(print).push(item);
      }
      for (const [, sameContent] of byFull) {
        if (sameContent.length > 1) groups.push(sameContent.slice());
      }
    }
  }
  groups.sort((left, right) => right[0].size * (right.length - 1) - left[0].size * (left.length - 1));
  const wasted = groups.reduce((total, group) => total + group[0].size * (group.length - 1), 0);
  return { groups, counters, wasted, skipped };
}

const dupesEngine = { findDuplicates, edgeDigest, readRange, digest, EDGE, MAX_FULL_READ };

if (typeof module !== 'undefined' && module.exports) module.exports = dupesEngine;
