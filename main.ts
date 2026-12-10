// Astral Age Sprint v2 — entrypoint (standard library only).
// Copies the 8-still sheet (keyframes.jpg) to $MAKEFUN_OUTPUT_DIR/entry.png
// and prints that path.
import { copyFileSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const src = join(here, "keyframes.jpg");
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const out = join(outDir, "entry.png");

const size = statSync(src).size;
if (size > 1_048_576) {
  throw new Error(`keyframes.jpg is ${size} bytes, over the 1 MiB gate cap`);
}

copyFileSync(src, out);
console.log(out);
