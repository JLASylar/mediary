import { build } from 'esbuild';
import { readFile, readdir, mkdir, writeFile, rm } from 'node:fs/promises';
import { basename, resolve } from 'node:path';


// Upstream components carry their palette as hex literals. On the web each
// one becomes a reference to the matching theme colour (with the literal as
// the fallback), so a theme that redefines the ramp restyles them too.
const PALETTE = {
  '6366f1': 'indigo-500', '4f46e5': 'indigo-600', '818cf8': 'indigo-400', '4338ca': 'indigo-700',
  'a5b4fc': 'indigo-300', 'c7d2fe': 'indigo-200', '10b981': 'emerald-500', '34d399': 'emerald-400',
  '059669': 'emerald-600', '22c55e': 'green-500',
};
const paletteTokens = {
  name: 'palette-tokens',
  setup(b) {
    b.onLoad({ filter: /frontend[\\/].*\.(jsx?|tsx?)$/ }, async (args) => {
      if (/\.native\.|node_modules/.test(args.path)) return undefined;
      const source = await readFile(args.path, 'utf8');
      const contents = source.replace(/(['"])#([0-9a-fA-F]{6})\1/g, (match, quote, hex) => {
        const name = PALETTE[hex.toLowerCase()];
        return name ? `${quote}var(--color-${name}, #${hex})${quote}` : match;
      });
      return { contents, loader: args.path.endsWith('x') ? 'jsx' : 'js' };
    });
  },
};

const outdir = resolve('src/static/ui');
const result = await build({
  entryPoints: { 'settings-islands': 'frontend/settings/index.js', 'markdown-islands': 'frontend/ui/mountMarkdownIslands.jsx' },
  outdir, bundle: true, splitting: true, format: 'esm', minify: true,
  target: ['es2022'], jsx: 'automatic', legalComments: 'external',
  resolveExtensions: ['.web.tsx', '.web.ts', '.web.jsx', '.web.js',
    '.tsx', '.ts', '.jsx', '.js', '.css', '.json'],
  alias: { 'react-native': 'react-native-web' },
  define: { 'process.env.NODE_ENV': '"production"', global: 'globalThis' },
  chunkNames: '[name]-[hash]', write: false, plugins: [paletteTokens],
});
const files = new Map(result.outputFiles.map((file) => [basename(file.path), file.contents]));
if (process.argv.includes('--check')) {
  const existing = new Set(await readdir(outdir));
  const missing = [...files.keys()].filter((name) => !existing.has(name)).sort();
  const unexpected = [...existing].filter((name) => !files.has(name)).sort();
  if (missing.length || unexpected.length) {
    const differences = [
      ...missing.map((name) => `Missing: ${name}`),
      ...unexpected.map((name) => `Unexpected: ${name}`),
    ];
    throw new Error(
      `UI assets differ:\n${differences.join('\n')}\nRun npm run build:ui and commit src/static/ui/`
    );
  }
  for (const [name, contents] of files) {
    if (!Buffer.from(await readFile(resolve(outdir, name))).equals(Buffer.from(contents))) {
      throw new Error(`Stale UI asset ${name}; run npm run build:ui and commit src/static/ui/`);
    }
  }
} else {
  await mkdir(outdir, { recursive: true });
  for (const name of await readdir(outdir)) {
    if (!files.has(name)) await rm(resolve(outdir, name));
  }
  for (const [name, contents] of files) await writeFile(resolve(outdir, name), contents);
}
console.log(`UI assets ${process.argv.includes('--check') ? 'verified' : 'built'} (${files.size} files)`);
