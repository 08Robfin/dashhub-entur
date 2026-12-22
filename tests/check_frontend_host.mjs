// Exercise Entur's widget text with the host's actual translation module.
// node tests/check_frontend_host.mjs DASHHUB_SOURCE DASHHUB_WEB_WITH_NODE_MODULES
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { createRequire, stripTypeScriptTypes } from 'node:module';
import { fileURLToPath } from 'node:url';
import { routesOf } from '../routes.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const host = path.resolve(process.argv[2]);
const require = createRequire(path.resolve(process.argv[3], 'package.json'));
const htm = require('htm');
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const catalogs = fs.readdirSync(path.join(host, 'web/src/i18n'));
function hostGlob(_patterns, options) {
  const out = {};
  for (const code of catalogs) {
    if (!!options.eager !== ['en', 'fr'].includes(code)) continue;
    for (const file of fs.readdirSync(path.join(host, 'web/src/i18n', code))) {
      if (!file.endsWith('.json')) continue;
      const data = read(path.join(host, 'web/src/i18n', code, file));
      out[`../i18n/${code}/${file}`] = options.eager ? data : async () => data;
    }
  }
  return out;
}
const hostSource = fs.readFileSync(path.join(host, 'web/src/core/i18n.ts'), 'utf8').replaceAll('import.meta.glob', 'hostGlob');
const hostModule = { exports: {} };
const hostJS = stripTypeScriptTypes(hostSource)
  .replace('import { signal } from "@preact/signals";', 'const { signal } = require("@preact/signals");')
  .replace(/\bexport /g, '') + '\nObject.assign(exports, { setLanguage, t, locale });';
vm.runInNewContext(hostJS,
  { exports: hostModule.exports, require, hostGlob, document: { documentElement: {} } });
const { setLanguage, t, locale } = hostModule.exports;
const widgets = {};
const html = htm.bind((type, props, ...children) => ({ type, props: props || {}, children }));
const context = {
  window: { DashHub: { html, t, locale, now: () => 1000, editing: { value: false },
    registerWidget: (name, component) => { widgets[name] = component; }, Icon: () => '', run: () => {},
    hooks: { useEffect: () => {}, useRef: value => ({ current: value }),
      useState: value => [typeof value === 'function' ? value() : value, () => {}] } } },
  routesOf, URLSearchParams, Date, console,
};
vm.createContext(context);
vm.runInContext(fs.readFileSync(path.join(root, 'widget.js'), 'utf8').replace(/^import .*?;\r?\n/, '') +
  '\nglobalThis.seed = (url, data) => recentResults.set(url, data);', context);
let itineraryLabel;
function text(node) {
  if (node == null || typeof node === 'boolean') return '';
  if (Array.isArray(node)) return node.map(text).join(' ');
  if (typeof node !== 'object') return String(node);
  if (typeof node.type === 'function') return text(node.type({ ...node.props, children: node.children }));
  if (node.props.class === 'entur-itinerary') itineraryLabel = node.props['aria-label'];
  return node.children.map(text).join(' ');
}
const from = 'NSR:StopPlace:1', to = 'NSR:StopPlace:2';
context.seed(`/p/entur/journeys?${new URLSearchParams({ from, to, bus_only: 'false' })}`, {
  updated: 1000, from_name: 'Universitetet, Kristiansand', to_name: 'Universitetet, Grimstad',
  items: [{ departure: 1300, arrival: 1900, duration: 600, legs: [], transfers: 0 }],
});
for (const code of catalogs) {
  const strings = read(path.join(root, 'locales', `${code}.json`));
  setLanguage(code, strings);
  await new Promise(resolve => setImmediate(resolve));
  for (const [key, value] of Object.entries(strings)) assert.equal(t(key), value, `${code}: ${key}`);
  const departures = text(widgets['entur.departures']({ w: {} }));
  assert.ok(departures.includes(strings['entur.configure_help']), code);
  const journey = text(widgets['entur.journey']({ w: { from, to } }));
  for (const key of ['entur.next_options', 'entur.more_entur']) assert.ok(journey.includes(strings[key]), `${code}: ${key}`);
  assert.ok(journey.includes(strings['entur.minutes'].replace('{minutes}', '10')), code);
  assert.ok(!journey.includes(strings['entur.minutes'].replace('{minutes}', '5')), code);
  const minutes = n => strings['entur.minutes'].replace('{minutes}', String(n));
  assert.ok(itineraryLabel.endsWith(`, ${minutes(10)}. ${strings['entur.open_entur']}`), code);
  itineraryLabel = undefined;
  const departing = text(widgets['entur.journey']({ w: { from, to, show_departure: true } }));
  assert.ok(departing.includes(strings['entur.minutes'].replace('{minutes}', '5')), code);
  assert.ok(!departing.includes(strings['entur.minutes'].replace('{minutes}', '10')), code);
  assert.ok(itineraryLabel.endsWith(`, ${strings['entur.departure']} ${minutes(5)}. ${strings['entur.open_entur']}`), code);
  const saved = text(widgets['entur.journeys']({ w: {} }));
  assert.ok(saved.includes(strings['entur.saved_help']), code);
  assert.doesNotMatch(`${departures} ${journey} ${saved}`, /entur\.(?!no\b)[a-z_]+/);
  console.log(`${code}: widget text, journey duration, editor hints and locale ${locale()} OK`);
}
console.log(`PASS: widget translation switching with the host's actual i18n module (${catalogs.length} languages)`);
