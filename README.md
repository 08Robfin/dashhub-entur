# Entur for DashHub

Norwegian stop departures and journey alternatives on your DashHub screen. Configure everything in the editor; the dashboard is for checking departures and opening trips.

This is an independent community extension, not an official Entur product. No login or API key is needed.

## Development preview

This branch targets DashHub's unreleased server-side remote search, introduced in [commit 353c3cf](https://github.com/alexistb2904/DashHub/commit/353c3cf8d3abd09d44e25dedce5b81a16249ad9c). It needs a DashHub build containing that feature. Stock 0.3.6 cannot search these stop fields. No new marketplace tag will be published until the supporting DashHub version is released and recorded in `dashhub.json`.

## Screenshots

Browser previews with live Entur responses: Nest Hub proportions at 1024 × 600, and phone portrait at 390 × 844. These are viewport captures, not physical-device photographs.

### Nest Hub layout

| Dark mode | Light mode |
| --- | --- |
| ![Entur at Nest Hub dimensions in dark mode](docs/screenshots/nest-hub-dark.jpg) | ![Entur at Nest Hub dimensions in light mode](docs/screenshots/nest-hub-light.jpg) |

### Phone layout

| Dark mode | Light mode |
| --- | --- |
| ![Entur on a portrait phone in dark mode](docs/screenshots/phone-dark.jpg) | ![Entur on a portrait phone in light mode](docs/screenshots/phone-light.jpg) |

## Widgets

| Widget | What it does |
| --- | --- |
| Stop departures | Shows upcoming departures from one stop across all lines, with optional line filters. |
| Journey alternatives | Shows upcoming ways to travel between two configured stops, including transfers and walking legs. |
| Saved journeys | Lists your configured journeys. Tap a journey to see its alternatives; use Back to return. Configure the return direction separately. |

## Install

For the current stable plugin, use DashHub 0.3.6 or later and download the ZIP from [the latest release](https://github.com/08Robfin/dashhub-entur/releases/latest). This development preview requires the search feature described above. Copy the `entur` folder into `%APPDATA%\com.dashhub.desktop\extensions\` on Windows, then restart the server from the DashHub tray menu. The result should be `extensions/entur/plugin.py`.

Alternatively, import the extension ZIP using Editor, Extensions, Install from ZIP, if that option is present in your DashHub version.

Add an Entur widget from the editor library, select it, and use the Content panel.

1. Open the Stop, From or To dropdown, type at least two characters, and select a matching stop. Each field searches directly; there is no separate search box or line selection step.
2. For a stop board, leave Only these lines empty to show every line at that stop, or select one or more line filters.
3. For a journey, choose From and To and optionally enable Buses only. Journeys can include transfers and other lines.
4. For saved journeys, choose Add an action under Saved journeys, then Entur and Saved journey. Configure one entry per journey. Add the return direction separately. Entries can be collapsed, reordered or removed using DashHub's normal controls.

All changes use DashHub's normal editor saving and undo history. Configured widgets also show live data in the editor preview. Existing widgets keep displaying their saved stops and journeys; to edit an older saved list, recreate its entries in the Saved journeys field.

Stop selection covers Norwegian stop places. This version does not accept street addresses as journey endpoints.

Stops with the same name include their municipality, such as Universitetet, Kristiansand and Universitetet, Grimstad. These names are bundled from Entur's official stop register, so displaying them makes no extra network requests. Coordinates are shown only if names still coincide within a municipality.

## Screens and layout

The widgets use DashHub's font, theme and accent colors. Headers, rows and time labels follow a shared typographic scale. Narrow tiles show fewer details rather than wrapping names into individual letters.

Start with a widget width of four buttons. DashHub's portrait-phone layout stacks these full-width widgets vertically. On desktop and tablets, resize widgets in the editor using their edges or Size and position, Width / Height. Very narrow tiles necessarily abbreviate stop names.

Tapping a departure or itinerary opens Entur in the default browser on the computer running DashHub. The dashboard device does not open its own tab. Stop rows open the stop board; journey alternatives open a matching travel search with the selected departure time. These actions require a screen with control permission; view-only screens cannot launch anything on the PC.

## Freshness and performance

Visible widgets refresh every 30 seconds. Minute countdowns update locally every 15 seconds, without another API request. Requests pause when the browser tab or widget is hidden. Several widgets or screens requesting the same source share a 30-second server cache; opening a saved journey fetches only that journey.

Journey navigation uses instant buttons without bounce or ripple effects. Recently viewed results are reused immediately while freshness checks continue.

Live estimates are marked **Live**, timetable times **Scheduled**, and cancelled departures **Cancelled**. Failed requests leave the last data visible with a connection warning. Data older than 150 seconds is explicitly marked out of date. Already departed items are removed from the displayed list.

The stop board requests the next two hours, up to 100 departures. Stop searches return at most 40 matches after a 300 ms pause in typing. Searches shorter than two characters return nothing; the full stop catalogue is never sent to the editor. DashHub cancels outdated search requests and keeps selected names in its normal saved label fields. The line picker uses a bundled catalogue, so configuration makes no requests to Entur. Each cache entry has its own lock; slow requests never hold up other cached boards. Catalogues are loaded in a worker thread during plugin startup. A trip search requests up to 20 alternatives, but Entur may return fewer within its search window. Use See more alternatives on entur.no to continue there.

## Languages

Widget text, editor labels, help, time units and validation messages have translations for all 16 languages offered by the upcoming DashHub update: English, French, German, Spanish, Italian, Portuguese, Dutch, Polish, Russian, Ukrainian, Turkish, Japanese, Chinese, Korean, Indonesian and Norwegian Bokmål. Tests check matching keys and placeholders in every file. The language choices available in your installation still depend on its DashHub version.

Norwegian Bokmål support has been merged into DashHub's development branch. Entur follows the language selected in DashHub and needs no separate language setting. Stop names, municipality names and line names come from Entur and are kept as supplied. Custom widget and journey titles are your own text and are not translated; leave a journey title empty to use the translated automatic name.

Compatibility was checked against upstream commit [9d68f24](https://github.com/alexistb2904/DashHub/commit/9d68f24), including the latest Norwegian updates and native search fields. The checks load the host's actual Python and frontend translation modules and exercise all 16 Entur catalogues, editor and action labels, widget text, journey durations and countdowns, and validation errors. Frontend checks run with isolated hook doubles; they do not replace device testing.

To repeat these checks with a DashHub source checkout (install its normal Python and web dependencies first):

```sh
python tests/check_host.py /path/to/DashHub
node tests/check_frontend_host.mjs /path/to/DashHub /path/to/DashHub/web
```

The frontend check requires Node 22.13 or newer. These checks also detect a newly offered host language without a matching Entur catalogue.

## Privacy and data

Stop and line searches use bundled catalogues locally. The extension sends selected stop IDs to `api.entur.io` over verified HTTPS to fetch departures and journeys. It identifies itself with the public `ET-Client-Name: 08robfin-dashhub-entur` header; that value is an application identifier, not a credential. Widget choices are stored in your normal DashHub deck. Other screens you authorize to view that deck can see those choices.

There are no analytics, API keys, downloaded runtime dependencies, or arbitrary external URLs accepted by the backend. Opening Entur on the host PC sends the selected stops and departure time to `entur.no`.

Data is supplied by [Entur's open services](https://developer.entur.no/docs/open-services/journey-planner), under NLOD. The compressed stop and line catalogues are generated from Journey Planner data, with its source and snapshot date recorded in `stop-catalog-source.json`. `python scripts/build_stop_catalog.py` regenerates them from the provider data before a release; stop names are not maintained by hand. Journey planning uses Journey Planner v3. Service disruptions beyond cancellations and departure delays are not included in this version.

`python scripts/build_stop_localities.py` refreshes the duplicate-name municipalities from Entur's official current-stop NeTEx export. This larger download and XML parsing happen only when maintaining the plugin; the installed extension reads a small compressed lookup during its background startup load.

## Publishing

The repository root must contain `plugin.py`, `dashhub.json`, `widget.js`, `widget.css` and `locales/en.json`, as this folder does. Publish a version tag such as `v1.0.0`, then submit the public repository to the [DashHub marketplace](https://dashhub.alexistb.com/publishing). A local ZIP alone does not create a marketplace listing.

The compact rows and responsive presentation were informed by [the IDFM DashHub extension](https://github.com/alexistb2904/dashhub-idfm). Its French transport backend, catalogues and branding are not included.
