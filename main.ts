// Astral Age Sprint — make.fun entry (program/v1).
// Copies the 8-still sheet (keyframes.jpg, made from video.mp4 with the
// exact commands in the bounty spec) to /output/entry.png and prints it.
// Standard library only; the video itself was made beforehand by
// generate_video.py in this repository.
import { copyFileSync, mkdirSync, statSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dir = dirname(fileURLToPath(import.meta.url));
const sheet = join(dir, "keyframes.jpg");
// The gate refuses a sheet over 1 MiB: fail loudly instead of handing in
// an entry that can never be judged.
const bytes = statSync(sheet).size;
if (bytes > 1048576) {
  throw new Error(`keyframes.jpg is ${bytes} bytes, over the 1 MiB gate`);
}
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
mkdirSync(outDir, { recursive: true });
const out = join(outDir, "entry.png");
copyFileSync(join(dir, "keyframes.jpg"), out);
console.log(out);
