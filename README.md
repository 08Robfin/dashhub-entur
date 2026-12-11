# Entur for DashHub

Norwegian stop departures and journey alternatives on your DashHub screen. Configure everything in the editor; the dashboard is for checking departures and opening trips.

This is an independent community extension, not an official Entur product. No login or API key is needed.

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

Use DashHub 0.3.6 or later. Download the ZIP from [the latest release](https://github.com/08Robfin/dashhub-entur/releases/latest). Copy the `entur` folder into `%APPDATA%\com.dashhub.desktop\extensions\` on Windows, then restart the server from the DashHub tray menu. The result should be `extensions/entur/plugin.py`.

Alternatively, import the extension ZIP using Editor, Extensions, Install from ZIP, if that option is present in your DashHub version.

Add an Entur widget from the editor library. In the editor, tap the Configure button at the top of the widget.

1. Search and select each stop in its single dropdown field.
2. For a stop board, leave Only these lines empty to show every line, or select the lines you want.
3. For a journey, choose From and To and optionally enable Buses only.
4. For saved journeys, use Add journey. Edit one journey at a time, then save the list. Add the return direction separately.

Configure appears only in the editor. Configured widgets also show live data in the editor preview. Existing widgets keep their saved stops and journeys.

Stop selection covers Norwegian stop places. This version does not accept street addresses as journey endpoints.

## Screens and layout

The widgets use DashHub's font, theme and accent colors. Headers, rows and time labels follow a shared typographic scale. Narrow tiles show fewer details rather than wrapping names into individual letters.

Start with a widget width of four buttons. DashHub's portrait-phone layout stacks these full-width widgets vertically. On desktop and tablets, resize widgets in the editor using their edges or Size and position, Width / Height. Very narrow tiles necessarily abbreviate stop names.

Tapping a departure or itinerary opens Entur in the default browser on the computer running DashHub. The dashboard device does not open its own tab. Stop rows open the stop board; journey alternatives open a matching travel search with the selected departure time. These actions require a screen with control permission; view-only screens cannot launch anything on the PC.

## Freshness and performance

Visible widgets refresh every 30 seconds. Minute countdowns update locally every 15 seconds, without another API request. Requests pause when the browser tab or widget is hidden. Several widgets or screens requesting the same source share a 30-second server cache; opening a saved journey fetches only that journey.

Journey navigation uses instant buttons without bounce or ripple effects. Recently viewed results are reused immediately while freshness checks continue.

Live estimates are marked **Live**, timetable times **Scheduled**, and cancelled departures **Cancelled**. Failed requests leave the last data visible with a connection warning. Data older than 150 seconds is explicitly marked out of date. Already departed items are removed from the displayed list.

The stop board requests the next 24 hours, up to 1,000 departures. The line picker contains lines found in that window. A trip search requests up to 20 alternatives, but Entur may return fewer within its search window. Use See more alternatives on entur.no to continue there.

## Privacy and data

Stop-name searches use the bundled catalogue locally. The extension sends selected stop IDs to `api.entur.io` over verified HTTPS to fetch departures and journeys. It identifies itself with the public `ET-Client-Name: 08robfin-dashhub-entur` header; that value is an application identifier, not a credential. Widget choices are stored in your normal DashHub deck. Other screens you authorize to view that deck can see those choices.

There are no analytics, API keys, downloaded runtime dependencies, or arbitrary external URLs accepted by the backend. Opening Entur on the host PC sends the selected stops and departure time to `entur.no`.

Data is supplied by [Entur's open services](https://developer.entur.no/docs/open-services/journey-planner), under NLOD. The compressed stop catalogue is generated from Journey Planner data, with its source and snapshot date recorded in `stop-catalog-source.json`. `python scripts/build_stop_catalog.py` regenerates it from the provider data before a release; stop names are not maintained by hand. Journey planning uses Journey Planner v3. Service disruptions beyond cancellations and departure delays are not included in this version.

## Publishing

The repository root must contain `plugin.py`, `dashhub.json`, `widget.js`, `widget.css` and `locales/en.json`, as this folder does. Publish a version tag such as `v1.0.0`, then submit the public repository to the [DashHub marketplace](https://dashhub.alexistb.com/publishing). A local ZIP alone does not create a marketplace listing.

The compact rows and responsive presentation were informed by [the IDFM DashHub extension](https://github.com/alexistb2904/dashhub-idfm). Its French transport backend, catalogues and branding are not included.
