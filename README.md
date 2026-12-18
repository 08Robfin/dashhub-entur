# Entur for DashHub

See Norwegian public transport departures and journey options on your DashHub screen. Set up your stops and journeys in the editor, then check departures and open trips from the dashboard.

An independent community extension powered by Entur. You can use it without an account or API key.

## Requirements

Entur requires **DashHub 0.3.7 or newer** for stop search in the editor. If you use DashHub 0.3.6, install Entur 1.0.3. The marketplace offers a version compatible with your DashHub installation.

## Screenshots

Browser previews with live Entur data at Nest Hub (1024 × 600) and portrait phone (390 × 844) sizes.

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

In DashHub, open **Editor → Extensions → Get from the marketplace** and search for **Entur**. You can also install it from its DashHub Store listing.

For manual installation on Windows, download the ZIP from [the latest GitHub release](https://github.com/08Robfin/dashhub-entur/releases/latest). If your editor offers **Install from ZIP**, select the downloaded file there. Otherwise, extract the `entur` folder into `%APPDATA%\com.dashhub.desktop\extensions\` so that `plugin.py` is inside `extensions/entur/`, then restart the server from the DashHub tray menu.

## Set up your widgets

Add an Entur widget from the editor library, select it, and use the Content panel.

1. Open the Stop, From or To dropdown, type at least two characters, and select a matching stop.
2. For a stop board, leave Only these lines empty to show every line at that stop, or select one or more line filters.
3. For a journey, choose From and To and optionally enable Buses only. Journeys can include transfers and other lines.
4. For saved journeys, choose Add an action under Saved journeys, then Entur and Saved journey. Configure one entry per journey. Add the return direction separately. Entries can be collapsed, reordered or removed using DashHub's normal controls.

All changes use DashHub's normal editor saving and undo history. Configured widgets also show live data in the editor preview. Existing widgets keep displaying their saved stops and journeys; to edit an older saved list, recreate its entries in the Saved journeys field.

Stop selection covers Norwegian stop places. This version does not accept street addresses as journey endpoints.

Stops with the same name include their municipality, such as Universitetet, Kristiansand and Universitetet, Grimstad. These names are bundled from Entur's official stop register, so displaying them makes no extra network requests. Coordinates are shown only if names still coincide within a municipality.

## Screens and layout

The widgets use DashHub's font, theme and accent colors. Narrow tiles show fewer details to keep the board readable.

Start with a widget width of four buttons. DashHub's portrait-phone layout stacks these full-width widgets vertically. On desktop and tablets, resize widgets in the editor using their edges or Size and position, Width / Height. Very narrow tiles necessarily abbreviate stop names.

Tapping a departure or itinerary opens Entur in the default browser on the computer running DashHub. The dashboard device does not open its own tab. Stop rows open the stop board; journey alternatives open a matching travel search with the selected departure time. These actions require a screen with control permission; view-only screens cannot launch anything on the PC.

## Freshness and performance

Visible widgets refresh every 30 seconds. Countdown labels update locally every 15 seconds, and requests pause when the browser tab or widget is hidden. Boards with the same stop and line selection share a 30-second cache. Opening a saved journey fetches its options.

Recently viewed journeys appear immediately while their data refreshes.

Live estimates are marked **Live**, timetable times **Scheduled**, and cancelled departures **Cancelled**. Failed requests leave the last data visible with a connection warning. Data older than 150 seconds is explicitly marked out of date. Already departed items are removed from the displayed list.

The stop board shows up to **20 upcoming departures**. At quieter stops, it can look up to 24 hours ahead and shows fewer than 20 when fewer are scheduled. If you select specific lines, the limit applies to departures on those lines. A journey search can also show up to 20 alternatives. Select **See more alternatives** to continue on Entur.

## Languages

Widget text, editor labels, help, time units and validation messages have translations for all 16 languages offered by DashHub 0.3.7: English, French, German, Spanish, Italian, Portuguese, Dutch, Polish, Russian, Ukrainian, Turkish, Japanese, Chinese, Korean, Indonesian and Norwegian Bokmål. The language choices available in your installation still depend on its DashHub version.

Norwegian Bokmål is available in DashHub 0.3.7. Entur follows the language selected in DashHub and needs no separate language setting. Stop names, municipality names and line names come from Entur and are kept as supplied. Custom widget and journey titles are your own text and are not translated; leave a journey title empty to use the translated automatic name.

## Privacy and data

Stop and line searches use bundled catalogues locally. The extension sends selected stop IDs and any departure-board line filters to `api.entur.io` over HTTPS to fetch departures and journeys. It identifies itself using the public client name `08robfin-dashhub-entur`. Widget choices are stored in your DashHub deck and are visible to screens you authorize to view that deck.

There are no analytics, API keys, downloaded runtime dependencies, or arbitrary external URLs accepted by the backend. Opening Entur on the host PC sends the selected stops and departure time to `entur.no`.

Data is supplied by [Entur's open services](https://developer.entur.no/docs/open-services/journey-planner), under NLOD. The compressed stop and line catalogues are generated from Journey Planner data, with its source and snapshot date recorded in `stop-catalog-source.json`. Journey planning uses Journey Planner v3. Service disruptions beyond cancellations and departure delays are not included in this version.

## Credits

The departure board layout was inspired by the [IDFM DashHub extension](https://github.com/alexistb2904/dashhub-idfm).
