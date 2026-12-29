// What is worth a machine's time here: a name that is read and never defined (a typo, a variable that was renamed, a
// missing require) is found before it is met at run time, in a branch that is rarely taken. And the same for what the
// parts offer each other on J (engine/run/context.js), which no-undef cannot see.
// The app's own Node modules only; the pages in app/features/screen/web share their names across script tags.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// 23 Dec 2026: J.ackAt was read in voice/speech.js and offered by nothing, ever: written "J.x && J.x()" or "J.x || 0",
// a part that is renamed or gone fails in silence. Given: J.x = ..., an object handed to J, and what engine/settings/settings.js
// returns (J is made of it).
const APP = fileURLToPath(new URL('../app', import.meta.url));
const SEAMS = ['laneSeam', 'pilotSeam', 'lookSeam', 'guardProof'];      // given by tests only
const ofJ = (n) => n.type === 'MemberExpression' && !n.computed && n.object.type === 'Identifier' && n.object.name === 'J';
let given = null;
function gather({ languageOptions, sourceCode }) {
  given = new Set(SEAMS);
  const names = (o) => { if (o && o.type === 'ObjectExpression') for (const p of o.properties) if (p.key) given.add(p.key.name); };
  const walk = (n, file) => {
    if (n.type === 'AssignmentExpression' && ofJ(n.left)) given.add(n.left.property.name);
    if (n.type === 'VariableDeclarator' && n.id.name === 'J') names(n.init);
    if (n.type === 'ReturnStatement' && file === path.join('core', 'engine', 'settings', 'settings.js')) names(n.argument);
    if (n.type === 'CallExpression' && n.arguments.length > 1 && n.arguments[0].name === 'J' && n.callee.property) {
      if (n.callee.property.name === 'assign') n.arguments.slice(1).forEach(names);
      if (n.callee.property.name === 'defineProperty') given.add(n.arguments[1].value);
    }
    for (const k of sourceCode.visitorKeys[n.type]) for (const c of [n[k]].flat()) if (c) walk(c, file);
  };
  for (const f of fs.readdirSync(APP, { recursive: true })) {
    if (!f.endsWith('.js') || /node_modules|\bweb\b|opencode.guard\b|\bpage\.js$/.test(f)) continue;       // (modules of another kind: OpenCode's guard, and page.js, a feature's window on the screen)
    walk(languageOptions.parser.parse(fs.readFileSync(path.join(APP, f), 'utf8'), { ecmaVersion: 'latest', sourceType: 'commonjs' }), f);
  }
}
const offered = { create(context) {
  if (!given) gather(context);
  return { MemberExpression(n) { if (ofJ(n) && !given.has(n.property.name)) context.report({ node: n, message: `J.${n.property.name} is offered by no part of the app` }); } };
} };

const node = Object.fromEntries(['require', 'module', 'exports', 'process', '__dirname', '__filename', 'console', 'Buffer', 'setTimeout', 'clearTimeout',
  'setInterval', 'clearInterval', 'setImmediate', 'clearImmediate', 'URL', 'URLSearchParams', 'fetch', 'AbortController', 'TextDecoder', 'TextEncoder',
  'queueMicrotask', 'structuredClone', 'performance', 'global', 'globalThis', 'WebSocket', 'AbortSignal', 'Intl'].map((k) => [k, 'readonly']));

const page = Object.fromEntries(['window', 'document', 'location', 'navigator', 'localStorage', 'innerWidth', 'innerHeight', 'addEventListener', 'requestAnimationFrame', 'crypto', 'DOMParser', 'devicePixelRatio', 'getComputedStyle', 'NodeFilter', 'MutationObserver'].map((k) => [k, 'readonly']));

export default [
  { ignores: ['**/node_modules/**', 'app/features/screen/web/**', '**/*.min.js'] },
  {
    files: ['app/**/*.js'],
    plugins: { app: { rules: { offered } } },
    languageOptions: { ecmaVersion: 'latest', sourceType: 'commonjs', globals: node },
    linterOptions: { reportUnusedDisableDirectives: 'off' },
    rules: { 'app/offered': 'error', 'no-undef': 'error', 'no-dupe-keys': 'error', 'no-unreachable': 'error', 'no-const-assign': 'error', 'no-dupe-args': 'error', 'no-func-assign': 'error' },
  },
  {
    files: ['app/features/models/opencode/guard/**/*.js'],
    languageOptions: { ecmaVersion: 'latest', sourceType: 'module', globals: node },
    linterOptions: { reportUnusedDisableDirectives: 'off' },
    rules: { 'no-undef': 'error', 'no-dupe-keys': 'error', 'no-unreachable': 'error', 'no-const-assign': 'error', 'no-dupe-args': 'error', 'no-func-assign': 'error' },
  },
  {
    files: ['app/features/screen/os/web/**/*.js', 'app/features/*/page.js'],
    languageOptions: { ecmaVersion: 'latest', sourceType: 'module', globals: page },
    linterOptions: { reportUnusedDisableDirectives: 'off' },
    rules: { 'app/offered': 'off', 'no-undef': 'error', 'no-dupe-keys': 'error', 'no-unreachable': 'error', 'no-const-assign': 'error', 'no-dupe-args': 'error', 'no-func-assign': 'error' },
  },
];
