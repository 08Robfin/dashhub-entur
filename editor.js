const { html, hooks, deck, editing, t } = window.DashHub;
const { useEffect, useRef, useState } = hooks;

export function routesOf(w) {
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

function StopPicker({ label, value, name, onChange }) {
  const [query, setQuery] = useState(name || value || "");
  const [options, setOptions] = useState([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [active, setActive] = useState(0);
  const typing = useRef(false);
  useEffect(() => { if (!typing.current) setQuery(name || value || ""); }, [value, name]);
  useEffect(() => {
    if (!open || query.trim().length < 2) { setOptions([]); return; }
    const controller = new AbortController();
    setBusy(true);
    const timer = setTimeout(async () => {
      setBusy(true); setError("");
      try {
        const response = await fetch(`/p/entur/stops?${new URLSearchParams({ q: query })}`, { signal: controller.signal });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || t("entur.api_error"));
        setOptions(data); setActive(0);
      } catch (error) {
        if (error.name !== "AbortError") { setError(error.message); setOptions([]); }
      } finally { if (!controller.signal.aborted) setBusy(false); }
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [query, open]);
  function pick(option) {
    typing.current = false;
    setOpen(false); setQuery(option.label); onChange(option.value, option.label);
  }
  return html`<label class="entur-field entur-stop-picker"><span>${label}</span>
    <input type="search" value=${query} autocomplete="off" placeholder=${t("entur.type_stop")}
      role="combobox" aria-label=${label} aria-expanded=${open} aria-autocomplete="list"
      onFocus=${() => setOpen(true)}
      onInput=${event => { typing.current = true; setQuery(event.currentTarget.value); setOpen(true); onChange("", "", true); }}
      onKeyDown=${event => {
        if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); setOpen(false); }
        if (event.key === "ArrowDown") { event.preventDefault(); setActive(Math.min(options.length - 1, active + 1)); }
        if (event.key === "ArrowUp") { event.preventDefault(); setActive(Math.max(0, active - 1)); }
        if (event.key === "Enter") { event.preventDefault(); if (open && options[active]) pick(options[active]); }
      }}/>
    ${open && html`<div class="entur-stop-results" role="listbox" aria-label=${label}>
      ${options.map((option, i) => html`<button type="button" key=${option.value} role="option"
        class=${i === active ? "entur-option-active" : ""} aria-selected=${value === option.value}
        onClick=${event => { event.preventDefault(); pick(option); }}>${option.label}${option.hint && html`<small>${option.hint}</small>`}</button>`)}
      ${busy && html`<p role="status">${t("entur.searching")}</p>`}
      ${error && html`<p role="alert">${error}</p>`}
      ${!busy && !error && !options.length && query.length >= 2 && html`<p>${t("entur.no_stops")}</p>`}
      ${query.length < 2 && html`<p>${t("entur.type_stop")}</p>`}
    </div>`}
  </label>`;
}

function RouteForm({ route, onChange }) {
  return html`<div class="entur-route-form">
    <div class="entur-endpoints">
      <${StopPicker} label=${t("entur.from")} value=${route.from} name=${route.from_name || route.from_query}
        onChange=${(id, name, typing) => onChange({ ...route, from: id, ...(typing ? {} : { from_name: name, from_query: name }) })}/>
      <${StopPicker} label=${t("entur.to")} value=${route.to} name=${route.to_name || route.to_query}
        onChange=${(id, name, typing) => onChange({ ...route, to: id, ...(typing ? {} : { to_name: name, to_query: name }) })}/>
    </div>
    <label class="entur-field"><span>${t("entur.journey_name")}</span>
      <input value=${route.title || ""} onInput=${event => onChange({ ...route, title: event.currentTarget.value })}/></label>
    <label class="entur-check"><input type="checkbox" checked=${!!route.bus_only}
      onChange=${event => onChange({ ...route, bus_only: event.currentTarget.checked })}/>${t("entur.bus_only")}</label>
  </div>`;
}

function Lines({ stop, selected, onChange }) {
  const [options, setOptions] = useState([]);
  useEffect(() => {
    if (!stop) { setOptions([]); return; }
    const controller = new AbortController();
    fetch(`/p/entur/lines?${new URLSearchParams({ stop })}`, { signal: controller.signal })
      .then(response => response.ok ? response.json() : [])
      .then(setOptions).catch(() => {});
    return () => controller.abort();
  }, [stop]);
  const ids = (selected || []).map(item => typeof item === "string" ? item : item.value);
  return html`<fieldset class="entur-line-filter"><legend>${t("entur.lines")}</legend>
    <p>${t("entur.all_lines_help")}</p><div class="entur-filter-chips">
      ${options.map(option => html`<button type="button" aria-pressed=${ids.includes(option.value)}
        onClick=${() => onChange(ids.includes(option.value) ? selected.filter(item => (item.value || item) !== option.value) : [...(selected || []), option])}>${option.label}</button>`)}
    </div>
  </fieldset>`;
}

function Configure({ w, close }) {
  const dialog = useRef(null);
  const [draft, setDraft] = useState(() => ({ ...w, routes: routesOf(w) }));
  const [route, setRoute] = useState(null);
  const [routeIndex, setRouteIndex] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const isList = w.type === "entur.journeys", isStop = w.type === "entur.departures";
  useEffect(() => { dialog.current?.showModal(); }, []);
  const validRoute = item => !!item.from && !!item.to && item.from !== item.to;
  async function save() {
    if ((isStop && !draft.stop) || (!isStop && !isList && !validRoute(draft))) {
      setError(t("entur.choose_exact_stops")); return;
    }
    if (route) { setError(t("entur.finish_route")); return; }
    setBusy(true); setError("");
    try {
      // Merge this widget into the current editor deck; preserve all unrelated edits.
      const next = structuredClone(deck.value);
      const widget = next.pages.flatMap(page => page.widgets).find(item => item.id === w.id);
      if (!widget) throw new Error(t("entur.widget_missing"));
      const keys = isList ? ["title", "routes"] : isStop ? ["title", "stop", "stop_name", "lines"] :
        ["title", "from", "to", "from_name", "to_name", "from_query", "to_query", "bus_only"];
      for (const key of keys) widget[key] = draft[key];
      const response = await fetch("/api/admin/deck", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(next) });
      if (!response.ok) throw new Error(t("entur.save_error"));
      deck.value = next;
      close();
    } catch (error) { setError(error.message); }
    finally { setBusy(false); }
  }
  return html`<dialog ref=${dialog} class="entur-config" aria-label=${t("entur.configure_widget")}
    onCancel=${close} onPointerDown=${event => event.stopPropagation()} onClick=${event => event.stopPropagation()}>
    <header><div><h2>${t("entur.configure_widget")}</h2><p>${t("entur.configure_intro")}</p></div>
      <button type="button" aria-label=${t("entur.close")} onClick=${close}>×</button></header>
    <div class="entur-config-body">
      ${(isStop || isList) && html`<label class="entur-field"><span>${t("entur.board_title")}</span><input value=${draft.title || ""}
        onInput=${event => setDraft({ ...draft, title: event.currentTarget.value })}/></label>`}
      ${isStop ? html`<${StopPicker} label=${t("entur.stop")} value=${draft.stop} name=${draft.stop_name || draft.query}
        onChange=${(id, name, typing) => setDraft({ ...draft, stop: id, ...(typing ? {} : { stop_name: name }), lines: [] })}/>
        <${Lines} stop=${draft.stop} selected=${draft.lines || []} onChange=${lines => setDraft({ ...draft, lines })}/>` : isList ? html`
        <div class="entur-config-routes">
          ${draft.routes.map((item, index) => html`<div class="entur-config-route" key=${index}>
            <div><strong>${item.title || `${item.from_name || item.from_query} to ${item.to_name || item.to_query}`}</strong>
              ${item.title && html`<small>${item.from_name || item.from_query} to ${item.to_name || item.to_query}</small>`}</div>
            <button type="button" disabled=${!!route} onClick=${() => { setRoute({ ...item }); setRouteIndex(index); }}>${t("entur.edit")}</button>
            <button type="button" disabled=${!!route} aria-label=${`${t("entur.remove")} ${item.title || index + 1}`}
              onClick=${() => setDraft({ ...draft, routes: draft.routes.filter((_, i) => i !== index) })}>×</button>
          </div>`)}
        </div>
        ${route ? html`<div class="entur-route-card"><h3>${t(routeIndex < 0 ? "entur.add_journey" : "entur.edit_journey")}</h3>
          <${RouteForm} route=${route} onChange=${setRoute}/>
          <div class="entur-config-actions"><button type="button" onClick=${() => setRoute(null)}>${t("entur.cancel")}</button>
            <button type="button" class="entur-primary" disabled=${!validRoute(route)} onClick=${() => {
              const routes = [...draft.routes];
              const value = { ...route, slot: route.slot || `route-${Date.now()}` };
              if (routeIndex < 0) routes.push(value); else routes[routeIndex] = value;
              setDraft({ ...draft, routes }); setRoute(null); setError("");
            }}>${t("entur.done")}</button></div>
        </div>` : html`<button type="button" class="entur-add-route" onClick=${() => { setRoute({}); setRouteIndex(-1); }}>
          + ${t("entur.add_journey")}</button>`}
      ` : html`<${RouteForm} route=${draft} onChange=${setDraft}/>`}
      ${error && html`<p class="entur-config-error" role="alert">${error}</p>`}
      <p class="entur-config-privacy">${t("entur.config_privacy")}</p>
    </div>
    <footer><button type="button" disabled=${busy} onClick=${close}>${t("entur.cancel")}</button>
      <button type="button" class="entur-primary" disabled=${busy || !!route} onClick=${save}>${t(busy ? "entur.saving" : "entur.save")}</button></footer>
  </dialog>`;
}

export function SettingsButton({ w }) {
  const [open, setOpen] = useState(false);
  if (!editing.value) return null;
  return html`<button type="button" class="entur-setup" onPointerDown=${event => event.stopPropagation()}
    onClick=${event => { event.stopPropagation(); setOpen(true); }}>${t("entur.setup")}</button>
    ${open && html`<${Configure} w=${w} close=${() => setOpen(false)}/>`}`;
}
