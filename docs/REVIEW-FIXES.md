# Review fixes in Entur 1.1.0

- Replaced the custom setup dialog with native editor fields. The plugin no longer writes `/api/admin/deck` or changes `deck.value`. Changes go through the editor's saving and undo history.
- Stop, From and To use `/p/entur/stops?q={query}`, with `debounce=300` and `min_chars=2`. The endpoint returns at most 40 matches, and empty searches return an empty list. No line selection is required before selecting stops.
- Optional departure line filters use a local line catalogue and show all departures when empty.
- Saved journeys use the native repeatable action list. The widget reads the entries and native saved labels; it does not execute the list when a journey is selected.
- Replaced the global request lock with a lock per cache key, with cleanup after completion, failure and cancellation. Unrelated cache hits and misses can complete during a slow request.
- Reduced departure requests from 24 hours / 1,000 items to two hours / 100 items. Visible widgets retain the 30-second refresh and shared cache.
- Catalogue reading, decompression and indexing run in `asyncio.to_thread` during startup.
- All widget text, units, editor fields and validation messages use translation keys. All 16 languages offered by the new host source, including Norwegian Bokmål, have matching key and placeholder coverage. French headings, subtitles and editor help were verified in the preview. Custom titles remain user text. Removed unused setup and journey-slot keys.
- Journey rows show duration beside the time range and the countdown beside the trailing chevron. Travel steps have separators. Headers keep the same 65 px height before and after opening a saved journey; hover styles are removed.
- Duplicate stop names include municipalities from the official NeTEx export. This adds a 61 KB bundled lookup and no search-time network requests.

## Validation

- 20 Python tests cover search bounds, native field configuration, municipality labels, startup threading, independent cache entries, coalescing, cancellation, input validation, normalization and host-PC opening.
- Two JavaScript tests cover native saved entries, their labels and older saved configurations.
- JavaScript syntax and Git whitespace checks pass.
- Built the upstream frontend at `353c3cf8d3abd09d44e25dedce5b81a16249ad9c`, and tested it against an isolated DashHub server with this plugin. Verified direct stop search, selected labels, optional line filtering, Undo/Redo, saved journey configuration and dashboard navigation. No browser errors were recorded during that test.
- Compared the search docs and field implementation in merge commit `40c912be5ac8356f520bebb7f0cd11cdb872e12e`; those files are unchanged from the tested search commit.
- Live Entur departures and both journey modes were checked during the review fixes.
- Rechecked against upstream `feat/ajout` at `9d68f24` after the Norwegian PR was merged and the host translations were updated. Native remote search still supports `{query}`, debounce, minimum characters and saved label metadata; the API break list remains empty.
- `tests/check_host.py` loads the real host Python API and checks all 53 keys in every offered language, including placeholder counts, widget/action labels, automatic journey titles and translated validation errors.
- `tests/check_frontend_host.mjs` loads the real host frontend translation module and checks switching between all 16 languages, widget text, journey durations/countdowns and editor hints. Hooks and HTML rendering are isolated test doubles; this is a translation integration check, not a browser layout test. No runtime dependencies or additional polling were added.

## Release compatibility

`dashhub.json` requires DashHub 0.3.7, which introduces the native server-side search used by this release. Stock 0.3.6 cannot search these new stop fields. Entur 1.0.3 remains available for DashHub 0.3.6. Build the installation archive with `python scripts/package_release.py` and publish a new version tag; existing version tags remain unchanged.

Existing stop IDs and older saved journeys remain readable. Older saved lists can be recreated as native entries when editing them. Their old configuration remains in the deck; the native list takes precedence once created.
