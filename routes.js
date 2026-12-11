// Keep configurations from earlier releases readable without writing to the deck.
export function routesOf(w) {
  if (Array.isArray(w.journeys)) {
    return w.journeys.flatMap((entry, i) => entry.do === "entur.journey" && !entry.off && entry.origin && entry.destination
      ? [{ ...entry, slot: i, from: entry.origin, to: entry.destination,
           from_label: entry.origin_label, to_label: entry.destination_label }] : []);
  }
  if (Array.isArray(w.routes)) return w.routes;
  const routes = [];
  for (let i = 1; i <= 8; i++) {
    const prefix = `j${i}_`;
    if (!(w[prefix + "enabled"] ?? i <= 3)) continue;
    const route = { slot: i };
    for (const key of ["title", "from", "to", "from_query", "to_query", "bus_only"]) route[key] = w[prefix + key];
    if (route.from && route.to) routes.push(route);
  }
  return routes;
}
