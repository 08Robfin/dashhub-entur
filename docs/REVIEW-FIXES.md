# Review fixes in this development preview

- Replaced the custom setup dialog with native editor fields. The plugin no longer writes `/api/admin/deck` or changes `deck.value`. Changes go through the editor's saving and undo history.
- Stop, From and To use `/p/entur/stops?q={query}`, with `debounce=300` and `min_chars=2`. The endpoint returns at most 40 matches, and empty searches return an empty list. No line selection is required before selecting stops.
- Optional departure line filters use a local line catalogue and show all departures when empty.
- Saved journeys use the native repeatable action list. The widget reads the entries and native saved labels; it does not execute the list when a journey is selected.
- Replaced the global request lock with a lock per cache key, with cleanup after completion, failure and cancellation. Unrelated cache hits and misses can complete during a slow request.
- Reduced departure requests from 24 hours / 1,000 items to two hours / 100 items. Visible widgets retain the 30-second refresh and shared cache.
- Catalogue reading, decompression and indexing run in `asyncio.to_thread` during startup.
- All widget text, units, editor fields and validation messages use translation keys. All 15 languages listed by the new host source, plus Norwegian Bokmål, have matching key and placeholder coverage. French headings, subtitles and editor help were verified in the preview. Custom titles remain user text. Removed unused setup and journey-slot keys.
- Journey rows show duration beside the time range and the countdown beside the trailing chevron. Travel steps have separators. Headers keep the same 65 px height before and after opening a saved journey; hover styles are removed.
- Duplicate stop names include municipalities from the official NeTEx export. This adds a 61 KB bundled lookup and no search-time network requests.

## Validation

- 20 Python tests cover search bounds, native field configuration, municipality labels, startup threading, independent cache entries, coalescing, cancellation, input validation, normalization and host-PC opening.
- Two JavaScript tests cover native saved entries, their labels and older saved configurations.
- JavaScript syntax and Git whitespace checks pass.
- Built the upstream frontend at `353c3cf8d3abd09d44e25dedce5b81a16249ad9c`, and tested it against an isolated DashHub server with this plugin. Verified direct stop search, selected labels, optional line filtering, Undo/Redo, saved journey configuration and dashboard navigation. No browser errors were recorded during that test.
- Compared the search docs and field implementation in merge commit `40c912be5ac8356f520bebb7f0cd11cdb872e12e`; those files are unchanged from the tested search commit.
- Live Entur departures and both journey modes were checked during the review fixes.

## Before publishing

The upstream feature is not released yet. `dashhub.json` still contains the existing stable value; it must be updated to the actual supporting DashHub version before a release tag is pushed. Stock 0.3.6 cannot search these new stop fields. This branch and its local preview ZIP are development builds, not a marketplace release.

Existing stop IDs and older saved journeys remain readable. Older saved lists can be recreated as native entries when editing them. Their old configuration remains in the deck; the native list takes precedence once created.
