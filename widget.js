import { routesOf } from "./routes.js";
const { html, hooks, registerWidget, Icon, t, now, editing, run } = window.DashHub;
const { useEffect, useRef, useState } = hooks;
const recentResults = new Map();
const routeName = (route, names = {}) => route.title || t("entur.route_name", {
  from: route.from_label || names[route.from] || route.from_name || route.from_query || t("entur.from"),
  to: route.to_label || names[route.to] || route.to_name || route.to_query || t("entur.to"),
});

function useStopNames(routes) {
  const [names, setNames] = useState({});
  const ids = [...new Set(routes.flatMap(route => [route.from, route.to]))].filter(Boolean).sort().join(",");
  useEffect(() => {
    if (!ids) return;
    const controller = new AbortController();
    let alive = true;
    fetch(`/p/entur/stops?${new URLSearchParams({ ids })}`, { signal: controller.signal })
      .then(response => response.ok ? response.json() : [])
      .then(options => { if (alive) setNames(Object.fromEntries(options.map(option => [option.value, option.label]))); })
      .catch(() => {});
    return () => { alive = false; controller.abort(); };
  }, [ids]);
  return names;
}
const openOnPC = (w, params) => { if (!editing.value) run(w, "entur.open", params); };
const recent = url => {
  const data = recentResults.get(url);
  return data && now() - data.updated < 150 ? data : null;
};

function useClock() {
  const [clock, setClock] = useState(now());
  useEffect(() => {
    const update = () => { if (!document.hidden) setClock(now()); };
    const timer = setInterval(update, 15000);
    document.addEventListener("visibilitychange", update);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", update); };
  }, []);
  return clock;
}

function useTransit(url) {
  const [result, setResult] = useState(() => ({ data: recent(url), error: "", loading: !recent(url) }));
  const element = useRef(null);
  const isEditing = editing.value;
  useEffect(() => {
    const saved = recent(url);
    setResult({ data: saved, error: "", loading: !!url && !saved });
    if (!url) return;
    let disposed = false, busy = false, visible = typeof IntersectionObserver !== "function";
    const controller = new AbortController();
    async function load() {
      if (disposed || busy || !visible || document.hidden) return;
      const cached = recent(url);
      if (cached && now() - cached.updated < 30) {
        setResult({ data: cached, error: "", loading: false });
        return;
      }
      busy = true;
      try {
        const response = await fetch(url, { signal: controller.signal, cache: "no-store" });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || t("entur.api_error"));
        recentResults.set(url, data);
        if (recentResults.size > 64) recentResults.delete(recentResults.keys().next().value);
        if (!disposed) setResult({ data, error: "", loading: false });
      } catch (error) {
        if (!disposed && error.name !== "AbortError") {
          setResult(previous => ({ ...previous, error: error.message, loading: false }));
        }
      } finally { busy = false; }
    }
    const observer = typeof IntersectionObserver === "function" ? new IntersectionObserver(entries => {
      const wasVisible = visible;
      visible = entries[0]?.isIntersecting ?? true;
      if (visible && !wasVisible) load();
    }) : null;
    if (element.current) observer?.observe(element.current);
    load();
    const timer = setInterval(load, 30000);
    document.addEventListener("visibilitychange", load);
    return () => {
      disposed = true;
      controller.abort();
      clearInterval(timer);
      observer?.disconnect();
      document.removeEventListener("visibilitychange", load);
    };
  }, [url, isEditing]);
  return { ...result, element };
}

const clockTime = value => new Date(value * 1000).toLocaleTimeString("nb-NO", {
  timeZone: "Europe/Oslo", hour: "2-digit", minute: "2-digit",
});
function relative(value, clock) {
  const minutes = Math.ceil((value - clock) / 60);
  if (minutes <= 0) return t("entur.now");
  return minutes < 60 ? `${minutes} min` : clockTime(value);
}

function Status({ result, clock }) {
  const stale = result.data && clock - result.data.updated > 150;
  return html`<footer class="entur-footer">
    <span role="status">${result.error ? t("entur.connection_error") : stale ? t("entur.stale") : result.data ?
      `${t("entur.updated")} ${clockTime(result.data.updated)}` : t("entur.source")}</span>
    <span>Entur</span>
  </footer>`;
}

function Header({ title, subtitle, back }) {
  return html`<header class="entur-header">
    ${back && html`<button type="button" class="entur-icon" aria-label=${t("entur.back")}
      onClick=${() => { if (!editing.value) back(); }}><${Icon} name="chevron-left" size=${22}/></button>`}
    <div class="entur-heading"><h2>${title}</h2>${subtitle && html`<p>${subtitle}</p>`}</div>
  </header>`;
}

function Placeholder({ result, configured }) {
  if (!configured) return html`<div class="entur-empty"><${Icon} name="map-pin" size=${22}/><strong>${t("entur.configure")}</strong><p>${t("entur.configure_help")}</p></div>`;
  if (result.error && !result.data) return html`<div class="entur-message" role="alert"><${Icon} name="wifi"/><p>${result.error}</p></div>`;
  if (result.loading) return html`<div class="entur-message" role="status">${t("entur.loading")}</div>`;
  return null;
}

function Departures({ w }) {
  const result = useTransit(w.stop ? `/p/entur/departures?${new URLSearchParams({ stop: w.stop })}` : null);
  const clock = useClock();
  const data = result.data;
  const filters = (w.lines || []).map(line => typeof line === "string" ? line : line.value);
  const stale = data && clock - data.updated > 150;
  const items = (data?.items || []).filter(item => item.departure >= clock - 20 &&
    (!filters.length || filters.includes(item.lineId)));
  return html`<section class="entur-panel" ref=${result.element}>
    <${Header} title=${w.title || data?.name || t("entur.departures")}
      subtitle=${filters.length ? (w.lines || []).map(line => line.label || line).join(" · ") : t("entur.all_lines")} w=${w}/>
    <div class="entur-content">
      <${Placeholder} result=${result} configured=${!!w.stop}/>
      ${data && html`<div class="entur-rows">
        ${items.map((item, index) => html`<button type="button" key=${`${item.serviceJourney}-${item.departure}-${index}`}
          onClick=${() => openOnPC(w, { stop: w.stop })}
          class=${`entur-row ${item.cancelled ? "entur-cancelled" : ""}`}
          aria-label=${`${item.line} ${item.destination}, ${clockTime(item.departure)}. ${t("entur.open_entur")}`}>
          <span class="entur-line">${item.line}</span>
          <span class="entur-destination"><strong title=${item.destination}>${item.destination}</strong>
            <small>${item.cancelled ? t("entur.cancelled") :
              `${clockTime(item.departure)} · ${stale ? t("entur.stale") : item.realtime ? t("entur.realtime") : t("entur.scheduled")}`}
              ${item.platform ? ` · ${t("entur.platform")} ${item.platform}` : ""}
              ${!item.cancelled && item.departure - item.aimed >= 60 ? ` · +${Math.round((item.departure - item.aimed) / 60)} min` : ""}</small>
          </span>
          <span class="entur-time">${item.cancelled ? "—" : relative(item.departure, clock)}<${Icon} name="chevron-right" size=${15}/></span>
        </button>`)}
        ${!items.length && html`<div class="entur-message">${t("entur.no_departures")}</div>`}
        ${data.limited && html`<p class="entur-note">${t("entur.limited")}</p>`}
      </div>`}
    </div>
    <${Status} result=${result} clock=${clock}/>
  </section>`;
}

function JourneyBoard({ route, back, w }) {
  const configured = route.from && route.to;
  const result = useTransit(configured ? `/p/entur/journeys?${new URLSearchParams({
    from: route.from, to: route.to, bus_only: String(!!route.bus_only),
  })}` : null);
  const clock = useClock();
  const data = result.data;
  const title = routeName(route, { [route.from]: data?.from_name, [route.to]: data?.to_name });
  const items = (data?.items || []).filter(item => item.departure >= clock - 20);
  return html`<section class="entur-panel" ref=${result.element}>
    <${Header} title=${title} subtitle=${t("entur.next_options")} back=${back} w=${w}/>
    <div class="entur-content">
      <${Placeholder} result=${result} configured=${configured}/>
      ${data && html`<div class="entur-rows">
        ${items.map((item, index) => html`<button type="button" key=${`${item.departure}-${index}`} class="entur-itinerary"
          onClick=${() => openOnPC(w, { origin: route.from, destination: route.to, departure: item.departure, bus_only: !!route.bus_only })}
          aria-label=${`${clockTime(item.departure)}–${clockTime(item.arrival)}. ${t("entur.open_entur")}`}>
          <div class="entur-itinerary-top"><strong>${t("entur.route_name", { from: clockTime(item.departure), to: clockTime(item.arrival) })}</strong>
            <b>${relative(item.departure, clock)}</b></div>
          <div class="entur-legs">${item.legs.map((leg, i) => html`<span key=${i} class=${leg.line ? "entur-leg" : "entur-walk"}>
            ${leg.line || html`<${Icon} name="walk" size=${15}/>`}
          </span>`)}</div>
          <div class="entur-itinerary-meta"><span>${Math.round(item.duration / 60)} min · ${item.transfers ?
            `${item.transfers} ${t("entur.transfers")}` : t("entur.direct")}</span><${Icon} name="chevron-right" size=${18}/></div>
        </button>`)}
        ${!items.length && html`<div class="entur-message">${t("entur.no_journeys")}</div>`}
        <button type="button" class="entur-entur" onClick=${() => openOnPC(w, { origin: route.from, destination: route.to, bus_only: !!route.bus_only })}>${t("entur.more_entur")}</button>
      </div>`}
    </div>
    <${Status} result=${result} clock=${clock}/>
  </section>`;
}

function Journeys({ w }) {
  const [selected, setSelected] = useState(null);
  const signature = JSON.stringify(w);
  useEffect(() => setSelected(null), [signature]);
  const routes = routesOf(w);
  const names = useStopNames(routes);
  const active = routes.find(route => route.slot === selected);
  if (active) return html`<${JourneyBoard} key=${active.slot} route=${active} back=${() => setSelected(null)} w=${w}/>`;
  return html`<section class="entur-panel">
    <${Header} title=${w.title || t("entur.journeys")} subtitle=${t("entur.choose_journey")} w=${w}/>
    <div class="entur-content"><div class="entur-rows">
      ${routes.map(route => html`<button type="button" key=${route.slot} class="entur-saved"
        aria-label=${routeName(route, names)}
        onClick=${() => { if (!editing.value) setSelected(route.slot); }}>
        <span class="entur-saved-icon"><${Icon} name="branch" size=${22}/></span>
        <span class="entur-destination"><strong>${routeName(route, names)}</strong>
          ${route.title && html`<small>${routeName({ ...route, title: "" }, names)}</small>`}</span>
        <${Icon} name="chevron-right" size=${20}/>
      </button>`)}
      ${!routes.length && html`<div class="entur-empty"><${Icon} name="branch" size=${22}/><strong>${t("entur.configure")}</strong><p>${t("entur.saved_help")}</p></div>`}
    </div></div>
    <footer class="entur-footer"><span>${t("entur.source")}</span><span>Entur</span></footer>
  </section>`;
}

registerWidget("entur.departures", Departures);
registerWidget("entur.journey", ({ w }) => html`<${JourneyBoard} route=${w} w=${w}/>`);
registerWidget("entur.journeys", Journeys);
