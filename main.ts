// Entry program for the "agent builds a game from one prompt" bounty.
//
// The house grades this entry by reading POST.json (the X post that carries
// the video). Our whole job here is to hand that file to the grader: copy
// POST.json from the bot directory into the output directory, byte for byte,
// and stay silent on success. Any failure is reported on stderr with exit 1.
//
// Node 22+, standard library only. No network, no clock, no randomness:
// two runs over the same input write exactly the same bytes.

import { copyFileSync, mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const botDir = process.env.MAKEFUN_BOT_DIR ?? "/bot";
const outputDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";

const sourcePath = join(botDir, "POST.json");
const targetPath = join(outputDir, "POST.json");

function fail(message: string): never {
  console.error(`main: ${message}`);
  process.exit(1);
}

let source: Buffer;
try {
  source = readFileSync(sourcePath);
} catch {
  fail(`POST.json not found in the bot directory (${sourcePath})`);
}

try {
  mkdirSync(outputDir, { recursive: true });
  copyFileSync(sourcePath, targetPath);
} catch (error) {
  const message = error instanceof Error ? error.message : String(error);
  fail(`could not copy POST.json to the output directory: ${message}`);
}

// A copy that silently truncated or corrupted the file would hand the
// grader a broken entry, so prove the bytes that landed are the bytes
// we read before calling it done.
const written = readFileSync(targetPath);
if (!written.equals(source)) {
  fail("the copied POST.json does not match the source bytes");
}
