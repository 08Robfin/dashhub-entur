import { test } from 'node:test';
import assert from 'node:assert/strict';
import { routesOf } from '../routes.js';

test('native journey entries keep their order and transport filter', () => {
  const w = { journeys: [
    { do: 'entur.journey', origin: 'a', destination: 'b', origin_label: 'Home', destination_label: 'Work', bus_only: true },
    { do: 'entur.journey', origin: 'b', destination: 'a', off: true },
    { do: 'windows.power', origin: 'x', destination: 'y' },
    { do: 'entur.journey', origin: 'c' },
    { do: 'entur.journey', origin: 'b', destination: 'a' },
  ] };
  assert.deepEqual(routesOf(w).map(r => [r.slot, r.from, r.to, !!r.bus_only]), [[0, 'a', 'b', true], [4, 'b', 'a', false]]);
  assert.equal(routesOf(w)[0].from_label, 'Home');
  assert.equal(routesOf(w)[0].to_label, 'Work');
});
test('old route arrays and fixed slots remain readable without mutating the deck', () => {
  const old = { routes: [{ slot: 7, from: 'a', to: 'b', title: 'Home' }] };
  assert.deepEqual(routesOf(old), old.routes);
  const fixed = { j1_from: 'a', j1_to: 'b', j2_enabled: false, j2_from: 'b', j2_to: 'a' };
  const before = JSON.stringify(fixed);
  assert.equal(routesOf(fixed).length, 1);
  assert.equal(JSON.stringify(fixed), before);
  assert.deepEqual(routesOf({ ...old, journeys: [] }), []);
});
