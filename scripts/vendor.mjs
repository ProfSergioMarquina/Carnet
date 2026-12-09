// Copie les bibliothèques externes de node_modules vers vendor/ (fichiers versionnés).
// Usage : npm install && npm run build
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const nm = (...p) => join(root, 'node_modules', ...p);
const out = (...p) => join(root, 'vendor', ...p);
const ensure = (dir) => mkdirSync(dir, { recursive: true });

// --- sql.js : chargeur JS + binaire WebAssembly embarqué en base64 ---------------
// Le binaire est inclus dans un <script> plutôt que chargé par fetch() :
// ainsi l'application fonctionne aussi ouverte directement en file://
// (les navigateurs refusent fetch() sur les fichiers locaux).
rmSync(out('sql.js'), { recursive: true, force: true });
ensure(out('sql.js'));
const sqlPkg = JSON.parse(readFileSync(nm('sql.js', 'package.json'), 'utf8'));
copyFileSync(nm('sql.js', 'dist', 'sql-wasm.js'), out('sql.js', 'sql-wasm.js'));
copyFileSync(nm('sql.js', 'LICENSE'), out('sql.js', 'LICENSE'));
const wasm = readFileSync(nm('sql.js', 'dist', 'sql-wasm.wasm'));
writeFileSync(out('sql.js', 'sql-wasm-binary.js'),
  `/* sql.js ${sqlPkg.version} — sql-wasm.wasm encodé en base64 (licence MIT, voir LICENSE). Généré par scripts/vendor.mjs. */\n` +
  `window.SQL_WASM_BASE64 = "${wasm.toString('base64')}";\n`);

// --- Polices : Inter (400–700) et JetBrains Mono (400–500), sous-ensembles latin ---
rmSync(out('fonts'), { recursive: true, force: true });
ensure(out('fonts', 'files'));
const fonts = [
  { pkg: 'inter', weights: [400, 500, 600, 700] },
  { pkg: 'jetbrains-mono', weights: [400, 500] }
];
const keepSubsets = ['latin', 'latin-ext'];
let css = '/* Polices auto-hébergées (SIL Open Font License 1.1, voir OFL-*.txt). Généré par scripts/vendor.mjs. */\n';
for (const { pkg, weights } of fonts) {
  copyFileSync(nm('@fontsource', pkg, 'LICENSE'), out('fonts', `OFL-${pkg}.txt`));
  for (const w of weights) {
    const src = readFileSync(nm('@fontsource', pkg, `${w}.css`), 'utf8');
    for (const block of src.split(/\n(?=\/\*)/)) {
      const m = block.match(/url\(\.\/files\/([^)]+?-(latin-ext|latin)-\d+-normal\.woff2)\)/);
      if (!m || !keepSubsets.includes(m[2])) continue;
      copyFileSync(nm('@fontsource', pkg, 'files', m[1]), out('fonts', 'files', m[1]));
      css += '\n' + block.trim()
        .replace(/src: [^;]+;/, `src: url(./files/${m[1]}) format('woff2');`) + '\n';
    }
  }
}
writeFileSync(out('fonts', 'fonts.css'), css);

// --- Tailwind : seule la licence est copiée ; le CSS est compilé par « npm run build:css » ---
ensure(out('tailwind'));
copyFileSync(nm('tailwindcss', 'LICENSE'), out('tailwind', 'LICENSE'));

console.log('vendor/ à jour (sql.js', sqlPkg.version + ', polices, licence Tailwind).');
