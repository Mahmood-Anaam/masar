// Copies front-end libraries and fonts from node_modules into static/ so that the
// application serves everything itself (no CDN; design §3).
import { copyFileSync, mkdirSync, readdirSync } from "node:fs";
import { join } from "node:path";

const nm = "node_modules";
const out = "static";

const files = [
  [`${nm}/htmx.org/dist/htmx.min.js`, `${out}/vendor/htmx.min.js`],
  [`${nm}/@alpinejs/csp/dist/cdn.min.js`, `${out}/vendor/alpine-csp.min.js`],
  [`${nm}/chart.js/dist/chart.umd.min.js`, `${out}/vendor/chart.umd.min.js`],
];

const fonts = {
  cairo: { pkg: "@fontsource/cairo", subsets: ["arabic", "latin"], weights: [400, 600, 700] },
  inter: { pkg: "@fontsource/inter", subsets: ["latin"], weights: [400, 500, 600] },
};

mkdirSync(`${out}/vendor`, { recursive: true });
for (const [src, dest] of files) copyFileSync(src, dest);

for (const [family, { pkg, subsets, weights }] of Object.entries(fonts)) {
  const dir = `${out}/fonts/${family}`;
  mkdirSync(dir, { recursive: true });
  const available = readdirSync(join(nm, pkg, "files"));
  for (const subset of subsets) {
    for (const weight of weights) {
      const name = `${family}-${subset}-${weight}-normal.woff2`;
      if (!available.includes(name)) throw new Error(`Missing font file ${name}`);
      copyFileSync(join(nm, pkg, "files", name), join(dir, name));
    }
  }
}
console.log("Vendored assets copied to static/.");
