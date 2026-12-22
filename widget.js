import { routesOf } from "./routes.js";
const { html, hooks, registerWidget, Icon, t, now, editing, run, locale } = window.DashHub;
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

const clockTime = value => new Date(value * 1000).toLocaleTimeString(locale(), {
  timeZone: "Europe/Oslo", hour: "2-digit", minute: "2-digit", hour12: false,
});
function relative(value, clock) {
  const minutes = Math.ceil((value - clock) / 60);
  if (minutes <= 0) return t("entur.now");
  return minutes < 60 ? t("entur.minutes", { minutes }) : clockTime(value);
}

function TransportIcon({ mode }) {
  if (mode === "foot") return html`<${Icon} name="walk" size=${15}/>`;
  return html`<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
    <rect x="5" y="3" width="14" height="16" rx="3"/><path d="M5 10h14M12 3v7M7 19v2m10-2v2M8 15h1m6 0h1"/>
  </svg>`;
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
  const filters = (w.lines || []).map(line => typeof line === "string" ? line : line.value).filter(Boolean);
  const params = new URLSearchParams({ stop: w.stop });
  if (filters.length) params.set("lines", [...new Set(filters)].sort().join(","));
  const result = useTransit(w.stop ? `/p/entur/departures?${params}` : null);
  const clock = useClock();
  const data = result.data;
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
              ${!item.cancelled && item.departure - item.aimed >= 60 ? ` · +${t("entur.minutes", { minutes: Math.round((item.departure - item.aimed) / 60) })}` : ""}</small>
          </span>
          <span class="entur-time">${item.cancelled ? "—" : relative(item.departure, clock)}<${Icon} name="chevron-right" size=${15}/></span>
        </button>`)}
        ${!items.length && html`<div class="entur-message">${t("entur.no_departures")}</div>`}
        ${data.limited && html`<p class="entur-note">${t("entur.limited", { count: data.items.length })}</p>`}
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
  const showDeparture = !!route.show_departure;
  return html`<section class="entur-panel" ref=${result.element}>
    <${Header} title=${title} subtitle=${t("entur.next_options")} back=${back} w=${w}/>
    <div class="entur-content">
      <${Placeholder} result=${result} configured=${configured}/>
      ${data && html`<div class="entur-rows">
        ${items.map((item, index) => {
          const departure = clockTime(item.departure);
          const times = `${departure}–${clockTime(item.arrival)}`;
          const value = showDeparture ? relative(item.departure, clock)
            : t("entur.minutes", { minutes: Math.round(item.duration / 60) });
          const detail = showDeparture ? `${t("entur.departure")} ${value}` : value;
          const label = showDeparture && value === departure ? times : `${times}, ${detail}`;
          return html`<button type="button" key=${`${item.departure}-${index}`} class="entur-itinerary"
              onClick=${() => openOnPC(w, { origin: route.from, destination: route.to, departure: item.departure, bus_only: !!route.bus_only })}
              aria-label=${`${label}. ${t("entur.open_entur")}`}>
              <span class="entur-trip-body">
                <span class="entur-trip-top"><strong>${times}</strong></span>
                <span class="entur-trip-bottom"><span class=${`entur-legs ${item.transfers ? "entur-multi-leg" : ""}`}>${item.legs.map((leg, i) => html`<span key=${i} class="entur-step">
                  ${i > 0 && html`<span class="entur-step-separator" aria-hidden="true"><${Icon} name="chevron-right" size=${12}/></span>`}
                  <span class="entur-transport" title=${leg.lineName || leg.to || ""}>
                    <${TransportIcon} mode=${leg.line ? leg.mode : "foot"}/>
                    ${leg.line && html`<span class="entur-leg">${leg.line}</span><span class="entur-leg-name">${leg.to}</span>`}
                  </span>
                </span>`)}</span></span>
              </span>
              <span class="entur-time">${value}<${Icon} name="chevron-right" size=${15}/></span>
          </button>`;
        })}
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
