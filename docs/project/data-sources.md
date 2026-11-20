# Data sources for Para-Oracle

_Last updated 2026-11-20. Sources: provider documentation and terms pages (URLs inline), live API requests sent on 2026-10-20, 2026-11-01, 2026-11-02 and 2026-11-11 (marked "verified live"), the Open-Meteo server source at commit 70a118d7 (https://github.com/open-meteo/open-meteo, file paths inline), and the repo outputs `output/startplaetze.csv`, `output/landeplaetze.csv`, `output/sites.json` and the script `airspace_briefing.py`; routing (openrouteservice, Google Maps terms, swisstopo profile) checked on 2026-11-07._

This is the reference for the weather, wind, launch-site, airspace, map and logistics data behind Para-Oracle's Swiss/Alpine paragliding planner. It also defines how forecast wind is matched to a launch's allowed wind sectors. Anything not verified is marked **(unverified)**, conclusions drawn from the evidence are marked **(inference)**, and team decisions without an external source are marked **(team assumption)**. Related docs: [data-pipeline.md](data-pipeline.md) (scripts, schemas, data-quality issues) and [generative-ui-a2ui.md](generative-ui-a2ui.md) (in-chat UI).

---

## 1. Ground rules: non-commercial use and SHV consent

> **Para-Oracle must stay strictly non-commercial**: no ads, no subscriptions, no paid tier, no in-app purchases. The Open-Meteo free tier ("Websites or apps that have subscriptions or display advertisements" count as commercial, https://open-meteo.com/en/terms), winds.mobi ("do not monetize", https://winds.mobi/api/2.3/openapi.json), RainViewer (personal and educational use only), thermal.kk7.ch (CC BY-NC-SA 4.0), OpenAIP (CC BY-NC 4.0) and Soaringmeteo content (CC BY-NC 4.0) all depend on it. The rule is also stated in [CLAUDE.md](../../CLAUDE.md).

> **SHV/FSVL data needs written consent before any public demo.** The SHV legal notice says "© SHV-FSVL … Alle Rechte vorbehalten" and requires prior written consent to reproduce any element (https://airspace.shv-fsvl.ch/legal). This covers the SHV airspace API and, by extension, the Infotafeln launch/landing data in `output/sites.json` (inference: the notice sits on the airspace site, and the Fluggebiete page itself only shows "© 2026 SHV FSVL"; treat both as all rights reserved). Contact the SHV before the Campus Pitch (30.10) or any public showing. The airspace contact is Dominik Mauchle (contact address on https://airspace.shv-fsvl.ch/doc). The same notice says only official publications are binding.

> **Safety framing.** Para-Oracle is a planning aid, not a briefing. `airspace_briefing.py` line 20 states that only the official publications (AIP, DABS, NOTAM) are binding. Every answer must keep that disclaimer and leave the decision to the pilot.

---

## 2. TL;DR: recommended MVP data stack

| # | Need | Source | Why | Licence / cost |
|---|---|---|---|---|
| 1 | Forecast: surface wind, gusts, rain probability, CAPE | **Open-Meteo** with `meteoswiss_icon_ch1` (1 km, 33 h) and `meteoswiss_icon_ch2` (2 km, 120 h) | No key, JSON, hourly, MeteoSwiss's own model | Free for non-commercial use (<10k calls/day). CC BY 4.0, attribution required |
| 2 | Forecast: wind aloft (850/700 hPa), lightning potential, updraft | **Open-Meteo** with `dwd_icon_d2` (2 km, ~48 h). Use `gfs_seamless` for boundary-layer height and lifted index | ICON-CH on Open-Meteo has **no** pressure-level or 80 m wind yet (verified live) | Same as above |
| 3 | Live wind at and near launches | **winds.mobi API** (aggregates MeteoSwiss, Holfuy, Pioupiou, FFVL, Windline, etc.), plus **MeteoSwiss `VQHA80.csv`** for official stations and the föhn gradient | One free JSON call returns the nearest stations with direction, mean and gust | AGPL code. Fair use, `User-Agent` required, no monetisation |
| 4 | Launch and landing sites with allowed wind sectors | The team's **SHV/FSVL poster extraction** (`output/sites.json`), cross-checked against the **ParaglidingEarth API** | SHV is authoritative for CH. PGE has machine-readable 8-octant ratings and covers the wider Alps | SHV: written consent needed. PGE: CC BY-SA 3.0 |
| 5 | Airspace and restrictions | **SHV/FSVL airspace API v2 (GeoJSON)** plus the **DABS PDF** (skybriefing / SHV archive), plus BAFU wildlife zones via **api3.geo.admin.ch** | Already used in `airspace_briefing.py`. No auth required (verified live) | SHV: all rights reserved, consent needed. Not an official briefing |
| 6 | Map in the chat | **swisstopo WMTS** (national map, glider chart, obstacles, wildlife zones) plus the **geo.admin height service**; **OpenTopoMap** outside CH | Free, no key, EPSG:3857 tiles that drop into Leaflet/MapLibre | Free under fair use. "© Data: swisstopo"; OpenTopoMap CC BY-SA |
| opt. | Getting there | **transport.opendata.ch**; **openrouteservice** for car, bike and hike | Timetable: no key, journey planner incl. `cableway`. ORS: free key, routes may be drawn on our map | "Timetable data: opentransportdata.swiss"; "© openrouteservice.org by HeiGIT, map data © OpenStreetMap contributors" |
| opt. | Thermal hotspots | **thermal.kk7.ch** tiles | Hotspot and skyway overlay | CC BY-NC-SA 4.0, `src=` parameter required, contact the author before using the tiles in your own map server |

---

## 3. Feature → data source mapping

| App feature | Primary source | Fields / call | Fallback or cross-check | Notes |
|---|---|---|---|---|
| **Where to fly** (candidate launches for a day/region) | `output/sites.json` (SHV Infotafeln) | name, coordinates, altitude, category, difficulty, normalised `wind_sectors` | ParaglidingEarth `getAroundLatLngSites` (also outside CH) | Normalised sectors do not exist yet (§13). Deduplicate first: 197 unique launches ([data-pipeline.md](data-pipeline.md)) |
| **Wind fit** (is the wind on the launch?) | Open-Meteo `meteoswiss_icon_ch1/ch2` 10 m wind + gusts; `dwd_icon_d2` 850/700 hPa | `wind_direction_10m`, `wind_speed_10m`, `wind_gusts_10m`, `wind_*_850hPa/700hPa`, `geopotential_height_*` | Nearest live station via winds.mobi `near-lat/near-lon`; MeteoSwiss local forecast E4 for mountain POIs | Deterministic `in_sector` tool (§13), not LLM reasoning |
| **Thunderstorm risk** | Open-Meteo `dwd_icon_d2` | `lightning_potential`, `cape`, `convective_inhibition`, `precipitation_probability`, `updraft` | `gfs_seamless` `lifted_index`; RainViewer or MeteoSwiss radar for "now" | No Blitzortung for warnings; no open live lightning source (§7) |
| **Föhn warning** | MeteoSwiss `VQHA80.csv` (live) | `pp0qffs0` QFF at LUG minus SMA (or KLO) | Open-Meteo `pressure_msl` at Lugano and Zurich (forecast) | Warning only, with the DHV/SHV caveat (§5) |
| **Airspace ceiling** | SHV airspace API v2 GeoJSON + DABS PDF | `Upper`/`Lower`, `ASType`, `ASClass`, `HX`, `DABS` | geo.admin height service for AGL limits; glider chart overlay | Always remind users to check DABS and NOTAM; reuse `airspace_briefing.py` |
| **Map base layers** | swisstopo WMTS (EPSG:3857) | `ch.swisstopo.pixelkarte-farbe` base; `ch.bazl.segelflugkarte`, `ch.bazl.luftfahrthindernis`, `ch.bafu.wrz-wildruhezonen_portal` overlays | OpenTopoMap outside CH; geo.admin identify on click | Aeronautical charts are not for operational use (§9) |
| **Getting there** | transport.opendata.ch `/connections` | from/to, date, time, `transportations[]=cableway` | opentransportdata.swiss NeTEx cableways (partial) | No open cable-car operating-status API; autumn revision closures need manual data (§11) |
| Live conditions (supporting) | winds.mobi `/stations/` | `last.w-dir`, `last.w-avg`, `last.w-max` | MeteoSwiss `VQHA80.csv` | Show next to every model wind |
| Thermal / XC potential (optional) | Open-Meteo `updraft` (ICON-D2), `boundary_layer_height` (GFS) | — | thermal.kk7.ch tiles; Paraglidable score; link-outs to Soaringmeteo etc. | Label as model guidance |

---

## 4. Weather forecasts

### 4.1 Open-Meteo (primary forecast API)

- **Endpoints:** `https://api.open-meteo.com/v1/forecast` (deterministic), `https://ensemble-api.open-meteo.com/v1/ensemble` (members), `https://api.open-meteo.com/v1/elevation` (DEM). Docs: https://open-meteo.com/en/docs, https://open-meteo.com/en/docs/meteoswiss-api
- **MeteoSwiss models** (https://open-meteo.com/en/docs/meteoswiss-api):

  | Model | Resolution | Time step | Forecast length | Runs |
  |---|---|---|---|---|
  | ICON-CH1 | 0.01° (~1 km) | hourly | 33 h | every 3 h |
  | ICON-CH2 | 0.02° (~2 km) | hourly | 120 h | every 6 h |

  The docs page says "Forecasts at elevated height levels are not yet integrated." Model IDs (verified live): `meteoswiss_icon_ch1`, `meteoswiss_icon_ch2`, `meteoswiss_icon_seamless`; ensembles `meteoswiss_icon_ch1_ensemble`, `meteoswiss_icon_ch2_ensemble`.
- **DWD ICON-D2** (`dwd_icon_d2`; alias `icon_d2` also worked live): 0.02° (~2 km), Central Europe incl. CH and AT, 15-minutely, 2 days, runs every 3 h. **Lightning potential and updraft exist only in ICON-D2.** The 800, 900 and 925 hPa levels are missing and interpolated. https://open-meteo.com/en/docs/dwd-api
- **Variable names** (https://open-meteo.com/en/docs):
  - Wind: `wind_speed_10m|80m|120m|180m`, `wind_direction_*`, `wind_gusts_10m`.
  - Pressure levels: `wind_speed_850hPa`, `wind_direction_700hPa`, `geopotential_height_850hPa`, … (1000 → 30 hPa; altitudes approximate, above sea level).
  - Convection and other: `cape`, `lifted_index`, `convective_inhibition`, `boundary_layer_height`, `precipitation_probability`, `lightning_potential`, `freezing_level_height`, `cloud_cover_low|mid|high`, `pressure_msl`.
  - **Clouds in the app** (verified live 2026-11-11 on `meteoswiss_icon_seamless`): `cloud_cover_low` (800 hPa to the ground), `cloud_cover_mid` (400–800 hPa) and `cloud_cover_high` (0–400 hPa) are ICON-CH's CLCL/CLCM/CLCH, and `cloud_base` is ICON-CH's `CEILING` (Open-Meteo `Sources/App/MeteoSwiss/MeteoSwissVariable.swift`, commit 954c561b). MeteoSwiss's parameter list (`params_icon-ch1-eps.csv`) says only "Ceiling, m". It is **above sea level**: over 1,731 hours with > 60 % low cloud at 32 alpine points, the lowest value at each point follows its terrain (2,923 m → 2,860 m), and only small undershoots below Open-Meteo's 90 m terrain occur. Where no layer covers more than half the sky, `cloud_base` is 20,900 m; past the horizon it is null. `visibility` is null for this model. The map's cloud layer adds these 4 variables to the wind grid's request: 7 variables still weigh 1 call per location (formula above).
  - Request parameters: `models`, `wind_speed_unit` (kmh/ms/kn/mph), `timezone` (`Europe/Zurich` or `auto`), `forecast_days` (0–16, default 7), `elevation` (used for statistical downscaling and grid-cell selection; `nan` disables downscaling; in a live test on 2026-10-20 it changed temperature but not wind within the same grid cell), `cell_selection` (`land`/`sea`/`nearest`).
- **Variable availability by model** (verified live 2026-10-20 at 46.70 N / 7.82 E; re-checked the same day for 10 m/80 m/850 hPa wind, CAPE, lightning potential, boundary-layer height and lifted index):

  | Variable | meteoswiss_icon_ch1 / ch2 | dwd_icon_d2 | icon_seamless | gfs_seamless | ecmwf_ifs025 |
  |---|---|---|---|---|---|
  | wind 10 m speed/dir, gusts | yes | yes | yes | yes | yes |
  | wind 80 m | **null** | yes | yes | yes | yes |
  | wind 850/700 hPa + geopotential | **null** | yes | yes | yes | yes |
  | CAPE, CIN | yes | yes | yes | yes | yes (CAPE) |
  | lifted_index | null | null | null | **yes** | null |
  | boundary_layer_height | null | null | null | **yes** | null |
  | lightning_potential | null | **yes** | yes (D2 range only) | null | null |
  | updraft (m/s) | null | **yes** | yes | null | n/t |
  | precipitation_probability (hourly) | **yes** (ensemble-based) | yes | yes | yes | yes |
  | freezing_level_height | yes | yes | yes | yes | null |

  _n/t = not tested._
- **Multi-model behaviour:** with several `models` in one call, each key gets a model suffix, e.g. `wind_speed_10m_meteoswiss_icon_ch1`. Several lat/lon pairs in one call return a JSON array (both verified live).
- **Grid requests and time handling** (verified live 2026-11-01 for the map's wind layer, `app/backend/para_oracle/wind.py`):
  - A form-encoded `POST https://api.open-meteo.com/v1/forecast` takes hundreds of points in one call (a 264-point grid answered in 0.5 s). GET with ~1,000 points fails with HTTP 414. POST is in the server source (`ForecastapiController.swift`) but not in the docs pages.
  - Cost is locations × max(1, variables × models / 10 × max(1, days / 14)) weighted calls, so 3 variables of one model for 7 days cost 1 call per point (pricing-page calculator; the server uses the same formula). The wind layer's request (3 hourly variables, `meteoswiss_icon_seamless`, 7 days) costs exactly 1 weighted call per location (verified live 2026-11-02).
  - **At most 1,000 locations per request:** a 1,001-point POST answered HTTP 400 (verified live 2026-11-02). The server also rejects a single request whose weight exceeds the hourly limit of 5,000 (`Sources/App/Helper/Vapor/ApiKeyManager.swift`, `withApiParameter`).
  - **How the free-tier limiter counts** (`Sources/App/Helper/Vapor/RateLimiter.swift` and `ApiKeyManager.swift`, `withFreeApiRateLimiter`, at commit 70a118d7): it checks *before* a request and rejects it (429) only if a window's usage has **already reached** its limit, then adds the request's weight when it completes. An error answer costs 1 call ("Some users do infinite retries on errors!"). The windows are fixed buckets, not sliding: a minute bucket starts at the second of the client's first request, and the hour and day buckets are clock hours and UTC days shifted by that second. Requests from one IP also run one at a time by default (`CONCURRENCY_LIMIT` 1, hard limit 5; production values **unverified**). The app paces itself on this (see `app/README.md`, "Wind layer"): chunks of ≤ 599 locations, one at a time, waiting while its own call ledger shows 600 calls within the last 60 s.
  - **Time axis:** with `forecast_days` the hourly axis starts at 00:00 of the day the request arrives (in the requested `timezone`), so two requests sent either side of midnight get different axes. `start_date`/`end_date` fix it: a one-location request with `timezone=GMT`, `start_date=2026-11-01` (already yesterday) and `end_date=2026-11-07` answered 168 hours from 2026-11-01 00:00 UTC (verified live 2026-11-02). The wind layer sends one start date for all chunks of a fetch.
  - **No `X-RateLimit-*` headers in production** (verified live 2026-11-02), although the server source sets them after each request (**inference:** stripped in front of the API servers). Clients must count their own calls.
  - **MeteoSwiss grids:** Open-Meteo stores ICON-CH1 at 0.01° and ICON-CH2 at 0.02° on a rotated grid. With `cell_selection=nearest` each requested point returns its nearest cell, and the returned `latitude`/`longitude` are that cell's. Cell centres are irregular in geographic coordinates, so two requested points occasionally return the **same cell** (verified live 2026-11-02); the wind layer shows such a cell once.
  - **Run cadence** (from `meta.json`, 2026-11-02): ICON-CH1 runs every 3 h and is available ~2 h after its initialisation; ICON-CH2 runs every 6 h (00/06/12/18 UTC) and is available ~3 h after, i.e. ~1 h after the ICON-CH1 run of the same time. The wind layer therefore refetches on new ICON-CH1 runs only.
  - `timezone=Europe/Zurich` applies the offset valid at request time to the whole answer and ignores DST: hours before the 25 Oct change and summer days come back an hour off. Request GMT (`timeformat=unixtime`) and convert in code with `zoneinfo`. The docs say the same ("DST changes within the requested range are ignored").
  - Hours past a model's horizon, and dates inside the accepted range that the API no longer holds, come back as HTTP 200 with `null` values, not an error. The Forecast API accepts start dates about 93 days back but holds only about the last month of MeteoSwiss data; older days come from the Historical Forecast API (MeteoSwiss back to 2025-07-28, free tier).
  - `meteoswiss_icon_seamless` is ICON-CH1 up to the CH1 run + 30 h, a 3 h linear blend, then ICON-CH2 to the CH2 run + 120 h. Earlier hours of today come from earlier runs.
  - Answers carry no model run time. `https://api.open-meteo.com/data/<model>/static/meta.json` gives `last_run_initialisation_time` and `last_run_availability_time` (unix seconds); metadata calls are not counted against the limits (https://open-meteo.com/en/docs/model-updates). The servers are eventually consistent, so wait about 10 minutes after availability.
  - ICON-CH still has no 80/120/180 m or pressure-level wind (all null). DWD's ICON-D2, ICON-EU and ICON Global switch to native grids after 30 Nov 2026 (https://open-meteo.com/en/docs/dwd-api): the model IDs stay, but cell positions and values may shift. Re-test winds aloft before the 11 Dec presentation.
- **Coverage:** ICON-CH1 and ICON-D2 both returned data at Chamonix, Innsbruck, the Dolomites and Briançon (verified live), so both cover the wider Alps.
- **Terms** (https://open-meteo.com/en/terms, https://open-meteo.com/en/pricing, https://open-meteo.com/en/licence):
  - Free tier is non-commercial only: under 10,000 calls/day, 5,000/hour, 600/minute, about 300,000/month. Limits apply per IP and per application; the terms warn that apps on shared hosts (Vercel, Netlify, Render) may be rate-limited earlier.
  - No API key needed on the free tier (keyless requests worked live).
  - Data is CC BY 4.0. Place a link such as "Weather data by Open-Meteo.com" (→ https://open-meteo.com/) wherever the data is shown.
  - Paid tiers (Standard 1M, Professional 5M, Enterprise 50M+ calls/month) allow commercial use; prices not listed.
- **Reliability (observation 2026-10-20, may be transient):** requests on the default `best_match` model containing `wind_gusts_10m` or `wind_speed_80m` with `forecast_days=3`, plus some `cloud_base`/`visibility` requests, timed out repeatedly (curl `HTTP 000` after 25–90 s), while explicit-model requests usually answered in under 0.3 s. Explicit-model requests (`meteoswiss_icon_ch1`, `dwd_icon_d2`, `meteoswiss_icon_seamless`) also timed out intermittently in later requests the same day. The free tier has no uptime guarantee. **Always set client timeouts, pick models explicitly, retry, and cache.**
- **Use in Para-Oracle:** hourly forecast per launch, and the forecast Lugano–Zurich föhn gradient from `pressure_msl` at both points.

### 4.2 MeteoSwiss Open Government Data (OGD)

- **Terms:** CC BY 4.0, credit "Source: MeteoSwiss" (the credit must not suggest MeteoSwiss endorses the app). No numeric rate limit, but excessive use and high-frequency re-downloading of the same content are prohibited and can lead to blocking. Warnings may only be reproduced promptly and unaltered. https://opendatadocs.meteoswiss.ch/general/terms-of-use
- **Access:** file downloads through the FSDI STAC API `https://data.geo.admin.ch/api/stac/v1/`. Per-request APIs are in development: an OGC EDR API for ICON-CH1/2 (beta) and an OGC Feature API for local forecasts (beta), both "until the end of the current year" (2026). https://opendatadocs.meteoswiss.ch/general/roadmap. As of 2026-11-01 neither is public: no base URL is published, the changelog up to 1.2.3 (2026-10-23) announces no API, and the roadmap image from 2026-08-20 runs the "ICON via Polytope REST API (Beta)" bar past January 2027. MeteoSwiss's Polytope server needs a token it issues internally (verified live).
- **NWP** (https://opendatadocs.meteoswiss.ch/e-forecast-data/e2-e3-numerical-weather-forecasting-model):
  - ICON-CH1-EPS: ~1 km, 11 members, 33 h, every 3 h; collection `ch.meteoschweiz.ogd-forecasting-icon-ch1`.
  - ICON-CH2-EPS: ~2.1 km, 21 members, 120 h, every 6 h; collection `ch.meteoschweiz.ogd-forecasting-icon-ch2`. (Open-Meteo rounds this to 0.02° / ~2 km.)
  - GRIB2 on the native icosahedral grid; files stay available for only **24 h**. Python helper: `meteodata-lab` (https://meteoswiss.github.io/meteodata-lab/).
  - Too heavy for the MVP; Open-Meteo already repackages these models.
- **Local (point) forecasts E4:** collection `ch.meteoschweiz.ogd-local-forecasting`, hourly runs, 9 days (https://opendatadocs.meteoswiss.ch/e-forecast-data/e4-local-forecast-data). **Used for rain and thunderstorm risk in `find_launch_sites`** (`app/backend/para_oracle/rain.py`, decision 11.11.2026 in meetings.md).
  - Point metadata (`ogd-local-forecasting_meta_point.csv`, collection asset, updated 2026-10-28; verified live 2026-11-11): 5,820 points = 1,118 stations, 4,071 postcode centres and **631 mountain POIs** (e.g. Niesen 2362 m, Fiescheralp 2218 m). The 2026-10-20 copy had 5,614 rows (912 stations).
  - Parameters (STAC item listing, verified live 2026-11-11), among others: `dkl010h0` (wind direction), `fu3010h0` (mean speed, km/h), `fu3010h1` (gust); rain: `rre150h0` (hourly total, mm), `rre003i0` (3 h total, mm), `rp0003i0` (3 h precipitation probability, %), `rreq10h0`/`rreq90h0` (10 %/90 % quantiles of the hourly total); `jww003i0` (MeteoSwiss weather symbol number over 3 h, integers 1–42 by day and 101–142 by night). Descriptions in `ogd-local-forecasting_meta_parameters.csv`; the symbol texts (DE/FR/IT/EN) are in MeteoSwiss's table `2022-02-14-Wetter-Icons-inkl-beschreibung-v1-an-website.xlsx` (linked from https://www.meteoswiss.admin.ch/weather/weather-and-climate-from-a-to-z/weather-symbols.html, read 2026-11-11). Thunderstorm symbols by their German text ("gewitterhaft", "Gewitter"): 12, 13, 23, 24, 25, 36–42 and 112, 113, 123–125, 136–142. The table's English texts for the night symbols are shifted against the numbers, so rely on the German. MeteoSwiss's symbol graphics are proprietary; only numbers and texts may be reused (E4 page). 
  - One STAC item per UTC day (`<YYYYMMDD>-ch`; the next day's item exists before it has runs), with every hourly run's files: `.../ogd-local-forecasting/<YYYYMMDD>-ch/vnut12.lssw.<YYYYMMDDHHMM>.<param>.csv`. Each file holds all points: `point_id;point_type_id;Date;<param>`, Latin-1, UTC times, ~30 MB, hourly values from the evening before the run to 9 days ahead. The 13:00 UTC run of 2026-11-11 was published at ~13:03 UTC; one file downloaded in under 1 s (verified live 2026-11-11).
  - Unlike Open-Meteo, no call counting; the terms only forbid excessive use and high-frequency re-downloads (see Terms above), so the backend downloads each run once and looks for a newer one at most hourly.
- **SwissMetNet stations A1:** about 160 automatic stations, collection `ch.meteoschweiz.ogd-smn` (https://opendatadocs.meteoswiss.ch/a-data-groundbased/a1-automatic-weather-stations).
  - Per station, e.g. `https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn/lug/ogd-smn_lug_t_now.csv` (10-min data, `;`-separated, timestamps appear to be UTC).
  - All current values in one file: `https://data.geo.admin.ch/ch.meteoschweiz.messwerte-aktuell/VQHA80.csv` (159 stations, ~10-min updates; verified live).
  - Wind: `dkl010z0` (direction, 10-min mean), `fu3010z0` (speed, km/h), `fu3010z1` (1 s gust peak, km/h); `fkl010z0`/`fkl010z1` are the same in m/s. Pressure: `pp0qffs0` (QFF), `pp0qnhs0` (QNH). Precipitation: `rre150z0`.
  - Metadata: `ogd-smn_meta_stations.csv`, `ogd-smn_meta_parameters.csv`.
- **Not available as OGD** (STAC collection list checked 2026-10-20): lightning, radio soundings, convection radar products (D4 "Planning is pending"). The roadmap said radio soundings and reflectivity-based radar products would be available "by end of September"; neither was listed on 2026-10-20. MeteoSwiss lightning data comes from the private company Météorage (https://www.meteoschweiz.admin.ch/wetter/messsysteme/atmosphaere/blitzortung.html).

### 4.3 meteoblue

- **Free Weather API:** 10M credits (about 2,500 calls), valid 1 year, max 1 h resolution; includes Basic, Wind, Clouds, Air and Trend packages; **Multimodel and Nowcast not included**. https://business.meteoblue.com/products/weather-apis/free-weather-api
- **Conflict:** the current page marks commercial use as included; an older page and search snippets say non-commercial. Clarify before use.
- **Use:** optional second opinion only (needs a key, credits run out).

### 4.4 Windy API

- **Point Forecast:** `POST https://api.windy.com/api/point-forecast/v2`; models arome, iconEu, iconD2, gfs and others (**no ECMWF**); levels surface…150h; parameters wind, windGust, cape, ptype, precip, lclouds and others. https://api.windy.com/point-forecast/docs
- **Testing tier:** free, 500 requests/day, but it "Returns randomly shuffled and slightly modified data", so it is unusable for real decisions. **Professional:** €990/year, 10,000 requests/day. https://api.windy.com/point-forecast/pricing
- **Map Forecast API:** free tier is GFS only (wind, temperature, pressure) for development; Professional €990/year. https://api.windy.com/map-forecast/pricing
- **Verdict:** link-outs only.

### 4.5 DWD Open Data

- `https://opendata.dwd.de` serves ICON, ICON-EU and ICON-D2 GRIB2 (`/weather/nwp/icon-d2/grib/`, runs 00–21 UTC every 3 h), plus radar and climate data, free of charge. The CDC terms give CC BY 4.0 with DWD as source. https://www.dwd.de/EN/ourservices/opendata/opendata.html, https://opendata.dwd.de/climate_environment/CDC/Terms_of_use.pdf
- **Use:** consume ICON-D2 through Open-Meteo, not raw GRIB.

---

## 5. Paragliding-specific forecasts and föhn

| Source | What | Access / API | Licence / cost | Use |
|---|---|---|---|---|
| **meteo-parapente.com** | Own soaring-tuned WRF-ARW model inspired by RASP; ~2.5 km core, 7.5 km outer; GFS initial/boundary conditions (meteo-parapente's self-description as quoted by a forum user, not a developer post: https://community.windy.com/topic/32826/arome-altitude-layers-a-survey; unverified on the site itself) | No public API found; SPA site | Pricing not verified | Link-out |
| **Soaringmeteo** (https://soaringmeteo.org/) | WRF over the Alps at 6 km (soarWRF, up to 4 days) and 2 km (shown in soarV2; horizon unverified); GFS at 25 km in soarV2 (legacy soarGFS: 50 km, 7 days) (https://soaringmeteo.org/towards-soarV2/). Thermal velocity, convective clouds, wind, emagrams, meteograms | Code on GitHub `soaringmeteo/soaringmeteo` (GPL-3.0, active Sept 2026); no documented data API | Site content **CC BY-NC 4.0**; donation-funded | Link-out; self-hosting the code is possible but heavy |
| **Paraglidable** (https://paraglidable.com/) | Neural network trained on ~10 years of weather and ~2M flights; flyability and XC scores | Free API key by email, **max 10 spots per key**, JSON/XML via `https://api.paraglidable.com/?key=<key>&format=JSON` (server code: `www/apps/api/get.php` in the repo); code https://github.com/AntoineMeler/Paraglidable (GPL-3.0, last push 2026-05-11) | Free; output licence not stated (unverified) | "Second-opinion" score for a few demo spots |
| **XC Skies** (https://xcskies.com/) | Soaring maps, route cross-sections, skew-T; ICON-D2 2.2 km and ICON-EU 6.5 km over the Alps | No API mentioned | Subscription after 30-day trial | Link-out |
| **SkySight** | Soaring forecasts | No public API found | ~$89/yr (per search results, unverified) | Link-out |
| **burnair** (https://www.burnair.ch/) | burnair Map (subscription), 2D wind forecasts at 1000 m/2500 m, thermal maps (unverified), XCTrack live tracking; burnair GmbH, Winterthur | No API or data licence mentioned | Paid | Link-out |
| **MeteoSwiss aviation ("Flugwetter")** | GAFOR, low-level SWC Alps, METAR/TAF; paid tailored products for hang-glider pilots via shop.meteoswiss.ch (per brochure) | No API identified | Free basic + paid | Link-out (details unverified) |
| **Soaring indices** | Open-Meteo `updraft` (ICON-D2, m/s), `boundary_layer_height` and `lifted_index` (GFS only), `cape` | See §4.1 | CC BY 4.0 | Rough thermal indicator, labelled as model guidance |

**Föhn indicator (Lugano–Zurich pressure difference)**

- Rule of thumb (DHV): stronger south wind falling into the lee valleys is usually expected only from a **3–4 hPa** Lugano–Zurich pressure difference; the SHV article uses 4 hPa as its reference value. Para-Oracle's thresholds of +4 hPa (south föhn) and −4 hPa (north föhn) are a **team assumption** (the north-föhn value has no source). **The SHV warns that the rule fails in both directions**: föhn-protected sites such as Marbach and Wolfenschiessen are flown at well over 4 hPa without föhn, and föhn broke through (with accidents) at a forecast difference under 4 hPa. The DHV article shows a föhn day with only ~2 hPa difference. Sources: https://www.dhv.de/media/jahre/2024/07_wetter/Wetterwissen/DHVmagazin_Artikel/F%C3%B6hn/1_2023_240_Misstraut_den_Foehndiagrammen.pdf, https://shv-fsvl.ch/fileadmin/files/redakteure/Allgemein/Sicherheit/Sicherheit/Schwer_erkennbare_Foehnlagen.pdf
- **Live:** `pp0qffs0` of LUG minus SMA (or KLO) from `VQHA80.csv` (verified live: 5.0 hPa on 2026-10-20 07:50 UTC).
- **Forecast:** Open-Meteo `pressure_msl` at Lugano and Zurich.
- Implement as a **warning**, never as a go/no-go rule.
- **In the app** (`app/backend/para_oracle/foehn.py`, decision 11.11.2026 in meetings.md): a warning in `find_launch_sites`, never a reason a launch fails. Per hour and direction, the gradient (Open-Meteo `pressure_msl`, `meteoswiss_icon_seamless`) gives 2 points at ≥ 4 hPa and 1 at ≥ 2 hPa; model gusts ≥ 30 km/h blowing down a föhn valley give 1 (south föhn: Andermatt, Altdorf, Glarus, Chur, Bad Ragaz, Meiringen; north föhn: Airolo, Biasca, Roveredo, Lugano); 700 hPa wind ≥ 40 km/h from the föhn side over the Gotthard (`icon_seamless`; MeteoSwiss ICON has 10 m only) gives 1. 3+ points is "likely", 2 "possible". All values, valleys, sectors and the side of the Alps per launch are **(team assumption)**. `pressure_msl` for `meteoswiss_icon_seamless` and 700 hPa wind for `icon_seamless` verified live 2026-11-11; the model points in the valleys lie on the valley floors (289–601 m, Andermatt 1,443 m). The model smooths valley gusts: with a 14.7 hPa north-föhn gradient forecast for 2026-11-13, ICON-CH1 gave Airolo only 33–37 km/h gusts **(inference: hence 30 km/h, not higher)**. Model `pressure_msl` is not station QFF, so the gradient can differ from the DHV/SHV station value by a few tenths of a hPa **(unverified)**.

Reference open-source tools: **flyxc** (MIT, https://github.com/vicb/flyxc), flight planning and tracking web app; **windy-plugin-pg** (npm), launch flyability from wind direction and speed only.

---

## 6. Live wind stations

- **winds.mobi** (recommended): free, community, open-source aggregator (https://github.com/winds-mobi, AGPL-3.0).
  - API 2.3: `https://winds.mobi/api/2.3/stations/`, `/stations/{id}/`, `/stations/{id}/historic/`; OpenAPI at `/api/2.3/doc`.
  - `/stations/` parameters: `limit` (max 500, default 20), `keys`, `provider`, `search`, `near-lat`/`near-lon`, `near-distance` (m), bounding box `within-pt1-lat/lon` + `within-pt2-lat/lon`, `is-peak`, `status`, `last-measure`, `ids`. `/historic/` takes `duration` (seconds, default 3600) and `keys`. (Read from the OpenAPI spec; `duration` values beyond the default not tested.)
  - Terms (OpenAPI description): (1) always send a `User-Agent` header that identifies you; (2) **do not monetize** (no paid app, subscription, in-app purchase or ads); (3) minimise calls and fetch several stations at once. Violators are blacklisted without notice.
  - Providers include meteoswiss, holfuy, windline, pioupiou, ffvl, slf, metar, kachelmannwetter, windy, thunerwetter, zermatt, aletsch and others (GitHub `winds-mobi-providers`, `providers/`).
  - Verified live: a `near-lat/near-lon` query returned Holfuy "Höhematte" and MeteoSwiss "Interlaken" with `last.w-dir`, `last.w-avg`, `last.w-max` (km/h) and `last._id` as epoch timestamp. Around the demo launch (example E in §12) the nearest station is Holfuy "Amisbühl" (`holfuy-1808`, 1315 m), followed by Holfuy "Hohwald" (1600 m).
- **Holfuy:** API V2.2 (`http://api.holfuy.com/live/`, `/archive/`) is password-protected; keys are generated **only for station owners/admins** (https://api.holfuy.com/). Use Holfuy data through winds.mobi.
- **MeteoSwiss SwissMetNet:** see §4.2 (`VQHA80.csv`, per-station `_t_now.csv`). Official, CC BY 4.0.
- **FFVL beacons (France):** the data.gouv.fr dataset (re-published 2026-10-08) lists more than 600 stations installed or referenced near free-flight sites; `balises.json` (station info) is updated daily and `releves.json` (readings) every 5 min. Licence: Licence Ouverte 2.0 (`lov2`) (https://www.data.gouv.fr/datasets/reseau-de-balises-meteo-de-la-ffvl-federation-francaise-de-vol-libre). Also available through winds.mobi (`ffvl` provider).
- **Windy stations / burnair map:** no usable open read API identified.

---

## 7. Thunderstorms, lightning and rain radar

- **Rain and thunderstorm risk in the app:** MeteoSwiss local forecasts (§4.2): rain amount and probability, and the thunderstorm weather symbols, not Open-Meteo, to spare the Open-Meteo call budget (decision 11.11.2026). The Open-Meteo fields below remain an option for a finer convection signal.
- **Forecast fields (Open-Meteo):** `lightning_potential` (J/kg, ICON-D2 only, ~48 h), `cape`, `convective_inhibition`, `lifted_index` (GFS), `precipitation_probability` (hourly, from ICON-CH ensembles).
- **MeteoSwiss radar (OGD)** (https://opendatadocs.meteoswiss.ch/d-radar-data, https://opendatadocs.meteoswiss.ch/d-radar-data/d1-precipitation-radar-products):
  - `ch.meteoschweiz.ogd-radar-precip`: CombiPrecip, PRECIP, PRECIP-SV every 5 min; ODIM HDF5 in LV95 (EPSG:2056); 14-day rolling window.
  - Hail: `ch.meteoschweiz.ogd-radar-hail` (Probability of Hail, MESHS). Convection products: "planning pending".
  - HDF5 needs server-side rendering into tiles, which is not trivial for the MVP.
- **RainViewer:** `https://api.rainviewer.com/public/weather-maps.json` (verified live) gives past radar tiles, 2 h at 10-min steps. Free for **personal and educational use only**; credit "RainViewer" with a link is requested. Since 2026-01-01: no nowcast, no satellite, only the Universal Blue colour scheme, **max zoom 7**, 100 requests/min per IP (https://www.rainviewer.com/api.html, https://www.rainviewer.com/api/transition-faq.html). Usable as a coarse rain overlay.
- **Blitzortung:** data is "for private and entertainment purposes" and **may not be used for storm warning systems**; raw data only for participants (station operators, non-commercial) or by explicit permission; CC BY-SA 4.0 (https://www.blitzortung.org/en/contact.php, https://www.blitzortung.org/en/cover_your_area.php). **Do not use Blitzortung in Para-Oracle's thunderstorm warnings.**
- **Live lightning:** no openly licensed source that may be used for warnings was found. MeteoSwiss lightning data comes from Météorage and is not OGD. Thunderstorm risk therefore comes from forecast fields only.

---

## 8. Launch-site and flying-area databases

- **SHV/FSVL Fluggebiete (Infotafeln):** PDFs per canton at https://www.shv-fsvl.ch/fluggebiete-sicherheit/fluggebiete/fluggebiete/; no KML/GPX/API. Each poster lists launch and landing sites with WGS84 coordinates, altitude, category, wind direction, difficulty and access.
  - **This is the source of the team's data:** `extract_launch_site_data.py` → `output/sites.json` (73 area records, one per PDF, 220 launch + 145 landing records), `output/startplaetze.csv`, `output/landeplaetze.csv`. Five PDFs are duplicates (Leukerbad (1)/(2), Marbach (1), Rigi (1), ValDeBagnes (1)); deduplicated there are 197 launches and 127 landings. Details: [data-pipeline.md](data-pipeline.md).
  - The `wind` column has **129 distinct spellings across the 220 launch rows**, mixing German, French and Italian (see §13).
  - **Legal:** all rights reserved; written consent required for reproduction (https://airspace.shv-fsvl.ch/legal). See §1.
- **ParaglidingEarth API** (https://paragliding.earth/api):
  - Endpoints (XML, and GeoJSON under `/api/geojson/`): `getAroundLatLngSites.php` (`lat`, `lng`, `distance` km, `limit`), `getBoundingBoxSites.php` (`north`, `south`, `east`, `west`), `getCountrySites.php` (`iso`), `getModifiedSites.php` (`timestamp` or `date`).
  - Fields: name, `takeoff_altitude` (appears to be m AMSL in live data, e.g. Amisbühl 1310), flying types, and **per-octant orientations N…NW: 0 = not suitable, 1 = possible, 2 = good** (nested `<orientations>` in XML; flat properties `N`, `NE`, … in GeoJSON). `style=detailled` (sic) adds landings, parking and rules.
  - No key documented. Licence **CC BY-SA 3.0** (share-alike). Verified live; the API answers directly on both `paragliding.earth` and `www.paraglidingearth.com` (no redirect).
- **DHV Geländedatenbank:** per-site Gutachten PDFs on service.dhv.de and an old Geländeliste PDF (2008); no public API or export found. Third-party apps (where2fly, paraglidingmap.com) say they use DHV data.
- **ParaglidingSpots:** Google Earth KMZ database v2.21 (Sept 2026); no API, no licence stated (https://www.paraglidingspots.com/).
- **hikeandfly.com:** shop and community site with shared hike-and-fly routes. Scraped by `scrape_hikeandfly_routes.py` (list URL at line 24; Swiss routes only) → `output/hikeandfly_routes_ch.json` (73 routes, no coordinates). No API; terms not checked.

---

## 9. Airspace and restrictions

- **SHV/FSVL airspace database** (map https://airspace.shv-fsvl.ch/map, docs https://airspace.shv-fsvl.ch/doc):
  - `GET /api/v2/geojson/airspaces` and `GET /api/v2/geojson/wildlife` (V2 stable; V1/BETA and native JSON also exist). Used by `airspace_briefing.py` (`SHV_API`, line 50).
  - Verified live: 359 airspaces (55 with `DABS: true`) and 61 wildlife zones, no auth.
  - Properties: `ASType` (CTR, TMA, R, Q, W, Airfield, …), `ASClass`, `HX`, `DABS`, `InactiveByAgreement`, `Informational`, `Upper`/`Lower` (metric and imperial; types m QNH, m AGL, FL, …), `Validity`, frequency, callsign.
  - OpenAir downloads: `switzerland-airspace-feet/metric.txt`, `switzerland-wildlife-*.txt`.
  - Licence not stated; the legal page requires written consent for reproduction (§1).
  - Existing output: 352 airspace briefings (311 unique sites) dated 2026-10-15, generated without DABS ([data-pipeline.md](data-pipeline.md)).
- **DABS (Daily Airspace Bulletin Switzerland):**
  - Today `https://www.skybriefing.com/o/dabs?today`; tomorrow from 16:00 `https://www.skybriefing.com/o/dabs?tomorrow` (`airspace_briefing.py` lines 254–259); SHV archive `https://airspace.shv-fsvl.ch/dabs-archive/YYMMDD/N` (line 265).
  - Today's chart is reissued at 09:00, 13:00 and 16:00 local time and the next day's version appears at 16:00 (code comments at `airspace_briefing.py` lines 52 and 281; no official source stating them, or whether they are local time or UTC, was found; unverified). The script caches it for 1 h (`DABS_MAX_AGE`, line 52).
  - SHV: every airspace user must check **both DABS and NOTAM**; Skybriefing NOTAM access costs CHF 49/yr (https://shv-fsvl.ch/en/fluggebiete-sicherheit/fluggebiete/airspace).
- **NOTAM:** no free machine-readable NOTAM API for CH found. EAD Basic is a web UI with free registration whose information "shall not be used for operational purposes"; a paid system-to-system (MyEAD) API is not described on that page (unverified) (https://www.ead.eurocontrol.int/cms-eadbasic/opencms/en/ead-solutions/ead-basic/). Para-Oracle links out and reminds the user.
- **swisstopo / FOCA (BAZL) / BAFU layers on geo.admin.ch** (IDs verified live via SearchServer):

  | Layer | ID |
  |---|---|
  | Glider chart | `ch.bazl.segelflugkarte` |
  | ICAO chart | `ch.bazl.luftfahrtkarten-icao` |
  | Aviation obstacles (cables) | `ch.bazl.luftfahrthindernis` |
  | Wildlife quiet zones | `ch.bafu.wrz-wildruhezonen_portal` |
  | Wildlife reserves | `ch.bafu.wrz-jagdbanngebiete_select` |
  | Federal hunting reserves | `ch.bafu.bundesinventare-jagdbanngebiete` |
  | Protected areas MIL (nature and bird reserves shown on the military aviation obstacle chart) | `ch.bafu.schutzgebiete-luftfahrt` |

  Identify (accepts `sr=4326`): `https://api3.geo.admin.ch/rest/services/api/MapServer/identify?geometryType=esriGeometryPoint&geometry=<lon>,<lat>&sr=4326&layers=all:<layerId>&tolerance=0&returnGeometry=false`. `airspace_briefing.py` queries the two `wrz` layers (lines 53–56).
  Digital aeronautical charts on geo.admin may not be used operationally; official aeronautical publications apply (https://www.geo.admin.ch/en/general-terms-of-use-fsdi).
- **OpenAIP:** `api.core.openaip.net` needs an API key (unauthenticated request → 403 "No authenticated user found", verified live). Content **CC BY-NC 4.0** (openaip.net footer). Useful for AT/DE/FR/IT airspace if coverage widens.

---

## 10. Flight tracks and thermals

- **thermal.kk7.ch:** thermal hotspot and skyway maps from ~3.8M flights (XContest, DHV-XC, syride, FFVL, Leonardo).
  - TMS tiles: `https://thermal.kk7.ch/tiles/skyways_all_all/{z}/{x}/{y}.png?src=<host>` and `.../thermals_jul_07/...` (verified live, HTTP 200). Use `{-y}` in XYZ clients. WMTS capabilities also exist. Hotspot downloads in GPX/CUP/WPT/CSV.
  - **CC BY-NC-SA 4.0.** `src=` is mandatory; contact the author before including the tiles in your own map server (https://thermal.kk7.ch/).
- **XContest:** no public API or developer terms found. Airspace tools at airspace.xcontest.org (obstacle export in XCTracer/GeoJSON per SHV). https://www.xcontest.org/world/en/
- **Leonardo:** no public API identified (not researched in depth).

---

## 11. Maps, terrain, access and logistics

**geo.admin.ch / swisstopo** (https://www.geo.admin.ch/en/general-terms-of-use-fsdi)

- Free, **no registration or key**, fair use (web apps with about 20,000 users/day count as fair use; contact info@geo.admin.ch before exceeding limits; no high-intensity scraping). Credit "© Data: swisstopo" plus each dataset's own terms on geocat.ch ("Legal restrictions").
- WMTS: `https://wmts.geo.admin.ch/1.0.0/<layer>/default/current/<3857|2056|4326|21781>/{z}/{x}/{y}.<png|jpeg>` (https://docs.geo.admin.ch/visualize-data/wmts.html). Verified tiles: `ch.swisstopo.pixelkarte-farbe` (jpeg) and `ch.bazl.segelflugkarte` (png) in EPSG:3857.
- Height service: `https://api3.geo.admin.ch/rest/services/height?easting=..&northing=..&sr=2056`, LV95/LV03 only, returns e.g. `{"height":"572.8"}` (verified). Outside CH it falls back to a 10 m neighbouring-country DEM (https://docs.geo.admin.ch/access-data/get-point-height.html). Used in `airspace_briefing.py` line 114.
- WGS84 → LV95: `https://geodesy.geo.admin.ch/reframe/wgs84tolv95?easting=<lon>&northing=<lat>&format=json` (verified).

**Other terrain and maps**

- **Open-Meteo Elevation API:** Copernicus GLO-90 (90 m), up to 100 points per call; credit Copernicus and Open-Meteo (https://open-meteo.com/en/docs/elevation-api).
- **OpenTopoMap:** `https://{a|b|c}.tile.opentopomap.org/{z}/{x}/{y}.png`, CC BY-SA. Required credit: "Kartendaten: © OpenStreetMap-Mitwirkende, SRTM | Kartendarstellung: © OpenTopoMap (CC-BY-SA)". Avoid heavy load (https://opentopomap.org/about).

**Access and logistics**

- **transport.opendata.ch** (https://transport.opendata.ch/docs.html): `https://transport.opendata.ch/v1/` with `/locations` (`query`, or `x` = lat / `y` = lon), `/connections` (from/to as name or "lat,lon", date, time, `transportations[]` = train/tram/ship/bus/`cableway`), `/stationboard`.
  - No key. No fixed per-client limit, but repeated identical queries get throttled, so cache. Credit "Timetable data: opentransportdata.swiss".
  - Since 5 Oct 2026 (History section of the docs, written in present tense): the API answers from its own copy of the national timetable using the open-source MOTIS planner (GTFS + GTFS-RT + OSM); `/v1` parameters and answers stay the same.
  - Verified live: Zürich HB → Grindelwald connection, and nearest stops around Interlaken.
- **openrouteservice** (https://openrouteservice.org, HeiGIT): `POST https://api.openrouteservice.org/v2/directions/{profile}/geojson`, profiles `driving-car`, `cycling-regular|road|mountain|electric`, `foot-hiking`; `extra_info=["traildifficulty"]` gives OSM's SAC scale. Free Standard plan: 2,000 directions a day, 40 a minute (openrouteservice.org/plans, via search result, 2026-11-07). Key in `.env` (`OPENROUTESERVICE_API_KEY`). Used by the app's `plan_route_to_launch`.
- **Google Maps Platform: not used.** Its terms forbid using the Core Services in an app that contains a non-Google map ("No Use With Non-Google Maps"), and our map is swisstopo's in MapLibre; the Routes API may be shown without a map, not next to another one (Service Specific Terms; checked 2026-11-07 via search results, re-check before relying on it). It also needs a billing account.
- **swisstopo has no routing service.** It publishes the hiking trails (`ch.swisstopo.swisstlm3d-wanderwege`: WMTS, identify, GeoPackage) and the height profile service (`POST https://api3.geo.admin.ch/rest/services/profile.json`, `sr` must be 2056 or 21781, verified live 2026-11-07). The app routes hikes itself on the trail sections from the identify service (`MapServer/identify` on `ch.swisstopo.swisstlm3d-wanderwege` with `returnGeometry=true`, 200 per page with `offset`, verified live 2026-11-09; `hikingtype` is filled only for `Alpinwanderweg`), takes the climb from this profile, and draws only the trails near the hike; openrouteservice is the fallback.
- **opentransportdata.swiss:** file data free without registration; API services need a registered access code and have request limits (paid above). Credit opentransportdata.swiss (https://opentransportdata.swiss/en/terms-of-use/).
- **Cable cars:** the "Cableways, ski lifts (NeTEx)" beta dataset (daily) contains **only some** cableways (https://opendata.swiss/en/perma/seilbahnen-netex@oevch). **No open live operating-status or revision-closure API was found.** Many Swiss lifts close for revision in autumn, so seasonal status needs manual curation or link-outs.

---

## 12. Example API calls (MVP)

Example launch: **Amisbühl/Beatenberg** (ParaglidingEarth: 46.7022 N, 7.82306 E, 1310 m, SE = 2). In the SHV data the closest match is "4 Amisbühl unten, 1310 m" (46.7027, 7.8233) in `Interlaken.pdf`, wind "alle" (inference: same launch, matched on name, altitude and coordinates).

**A. Surface wind, gusts, rain, convection (ICON-CH1 + CH2)**, tested with 1–2 forecast days; keys come back with a model suffix:
```
https://api.open-meteo.com/v1/forecast?latitude=46.7022&longitude=7.8231&elevation=1310
 &hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation_probability,precipitation,
         cape,convective_inhibition,freezing_level_height,cloud_cover_low,cloud_cover_mid,cloud_cover_high
 &models=meteoswiss_icon_ch1,meteoswiss_icon_ch2&timezone=GMT&timeformat=unixtime&forecast_days=2&wind_speed_unit=kmh
```

**B. Wind at 10 m / 80 m / 850 hPa / 700 hPa, gusts, CAPE, rain probability, lightning (ICON-D2)**, all non-null (verified live; `updraft` tested separately):
```
https://api.open-meteo.com/v1/forecast?latitude=46.7022&longitude=7.8231&elevation=1310
 &hourly=wind_speed_10m,wind_direction_10m,wind_gusts_10m,wind_speed_80m,wind_direction_80m,
         wind_speed_850hPa,wind_direction_850hPa,wind_speed_700hPa,wind_direction_700hPa,
         geopotential_height_850hPa,geopotential_height_700hPa,cape,precipitation_probability,
         lightning_potential,updraft
 &models=dwd_icon_d2&timezone=GMT&timeformat=unixtime&forecast_days=2
```
Both ask for GMT unix times on purpose: `timezone=Europe/Zurich` ignores DST (§4.1), so convert to Swiss time in code. A and B can be merged with `models=meteoswiss_icon_ch1,dwd_icon_d2`; every key then carries a model suffix.

**C. Boundary-layer height and lifted index (GFS only):** `...&hourly=boundary_layer_height,lifted_index&models=gfs_seamless`

**D. Ensemble spread of gusts:** `https://ensemble-api.open-meteo.com/v1/ensemble?latitude=46.7022&longitude=7.8231&hourly=wind_speed_10m,wind_gusts_10m&models=meteoswiss_icon_ch1_ensemble`

**E. Live stations near the launch** (send a `User-Agent` such as `para-oracle (uzh seminar)`):
`https://winds.mobi/api/2.3/stations/?near-lat=46.7022&near-lon=7.8231&limit=5&keys=name&keys=alt&keys=loc&keys=pv-name&keys=status&keys=last._id&keys=last.w-dir&keys=last.w-avg&keys=last.w-max`

**F. Föhn now:** download `VQHA80.csv`, compute `QFF(LUG) − QFF(SMA)` from `pp0qffs0`. Warn at ≥ 4 hPa (south föhn) or ≤ −4 hPa (north föhn) (team assumption); the DHV mentions 3–4 hPa, and föhn can occur below it (§5).

**G. Sites around a point:** `https://paragliding.earth/api/geojson/getAroundLatLngSites.php?lat=46.69&lng=7.86&distance=20&limit=50` (the `www.paraglidingearth.com/api/...` form also works, served directly).

**H. Airspace:** `https://airspace.shv-fsvl.ch/api/v2/geojson/airspaces`, filtered client-side (point-in-polygon; altitude limits vs launch altitude and terrain from the height service), plus the DABS PDF for the date. Prefer calling `airspace_briefing.py point` as a tool.

---

## 13. Wind-sector matching

1. **Direction convention.** Open-Meteo `wind_direction_*`, MeteoSwiss `dkl010z0` and winds.mobi `w-dir` all give the direction the wind blows **from**, in degrees (0 = N, 90 = E). On 2026-10-20 at 07:50 UTC Interlaken read 43° on MeteoSwiss and 58° on winds.mobi (consistent within normal variation; the wind was light and variable, 43°–225° in the MeteoSwiss 10-min values from 07:00 to 07:50 UTC). A launch "SW" accepts wind **from** SW (225°).
2. **Normalise each launch's `wind` text once**, offline (LLM-assisted plus human review), into degree sectors, e.g. `wind_sectors: [[202.5, 292.5]]`, stored in `output/sites.json`. Real spellings from `output/startplaetze.csv`: "SW-W", "SO–SW", "W NW N | O NO N", "alle", "Ouest / SudSudOuest", "SE – SO", "Ost bis Südwest. Keinesfalls bei Nordwest bis Westwind (Leethermik mit Rotoren)", "Bise NO-O".
   - **Language trap (safety-critical):** in German O = Ost (E), SO = Südost (SE), NO = Nordost (NE). In French and Italian O = Ouest/Ovest (W), SO = Sud-Ouest/Sud-Ovest (SW), NO = Nord-Ouest/Nord-Ovest (NW). "SO–SW" on a German poster (`Braunwald.pdf`) means SE→SW; "SE – SO" on a French poster (`ValDeBagnes.pdf`) means SE→SW. Reading the wrong language recommends launching in **tailwind**. Detect each poster's language before mapping (extraction aliases for the wind column in several languages: `extract_launch_site_data.py` lines 52–53).
   - A single direction X becomes [X − 22.5°, X + 22.5°]. A range "A-B" runs clockwise A→B. "alle" means [0, 360]. "|" or "," separates sectors. Negations ("Keinesfalls bei …") must be kept as exclusions.
   - **As implemented** (`app/backend/para_oracle/launch_sites.py`, 2026-11-05): a range takes the **shorter** way round, not clockwise, because the posters write "SW-SO" and "SO-SW" for the same south-facing launch, and "O-N" for E→N (Herlisberg). The shorter way is also the cautious reading. A 180° range ("SE - NW", Jaman) is refused. Free-text cases go through a hand-reviewed override table. 184 of 197 unique launches get sectors; the rest are listed by the tool as not checked (team assumption; to be reviewed by an experienced pilot).
   - Cross-check against ParaglidingEarth octants (2 = good, 1 = possible) and flag disagreements for manual review.
3. **Containment test (wrap-safe):**
   ```python
   def in_sector(d, frm, to, margin=0.0):
       span = (to - frm) % 360 or 360  # full circle if frm == to after normalisation
       return (d - frm + margin) % 360 <= span + 2 * margin
   ```
   Tested: `in_sector(250, 202.5, 292.5)` → True, `in_sector(200, 202.5, 292.5)` → False, with `margin=22.5` → True; wrap-around `in_sector(10, 315, 45)` → True. **Caveat:** any sector with `frm == to` becomes a full circle, so a mis-parsed range (e.g. "SE – SO" read as German SE→SE = [135, 135]) would accept every direction. Only "alle" may produce a full circle; reject `frm == to` during normalisation.
4. **Pick the right wind for launch height.** Use the 10 m wind of the launch grid cell (ICON-CH1 1 km is best; `elevation=` does not adjust wind, but it changes which grid cell is selected, verified live). Also interpolate the pressure-level wind at launch altitude using `geopotential_height_850hPa` (~1.5 km) and `..._700hPa` (~3 km). Model 10 m wind in alpine valleys often misses local valley and thermal winds, so always show the nearest live station at similar altitude (winds.mobi).
   - **As implemented** (`app/backend/para_oracle/tools/launch_sites.py`, decision 20.11.2026 in meetings.md): ICON-CH 10 m wind at the launch; DWD ICON (`icon_seamless`) 80–180 m and pressure-level wind at 100, 200 and 500 m above the launch (nearest model height, not interpolated, as in `wind_aloft.py`), failing an hour at the pilot's wind limit; ICON-CH 10 m wind and gusts at the launch's nearest landing in that hour and the next, failing at the limits. Live stations are not used yet.
5. **Hourly traffic light** (thresholds are **team assumptions to validate with an experienced pilot**, not sourced; keep them in a config file and label them as heuristics in the UI):
   - **Green:** direction in sector, mean wind and gusts below limits, LPI ≈ 0, low precipitation probability, no föhn flag.
   - **Yellow:** within the ±22.5° margin, marginal speed or gust spread, rising CAPE or LPI, or 2–4 hPa föhn gradient.
   - **Red:** outside sector or tailwind, gusts too strong, LPI > 0 or thunderstorm signals, ≥ 4 hPa föhn, or strong 700 hPa wind from the opposite side of the slope (lee/rotor risk). **As implemented** (2026-11-20): lee is a warning, not red: the wind 500 or 1,000 m above the launch at ≥ 15 km/h from more than 90° outside the launch's sectors **(team assumption)**.
6. **Render** as an A2UI or map card: launch markers coloured by status, wind-rose arcs for allowed sectors, and the forecast arrow; clicking a launch opens the hourly table (see [generative-ui-a2ui.md](generative-ui-a2ui.md)). Always add the disclaimer that official DABS/NOTAM and the pilot's own judgement are binding.

---

## 14. Licence and attribution checklist

| Source | Licence / terms | Attribution text | Non-commercial only? | Action needed |
|---|---|---|---|---|
| Open-Meteo (forecast, ensemble, elevation) | CC BY 4.0 data; free API tier terms | "Weather data by Open-Meteo.com" (linked); elevation also "Copernicus" | **Yes** (free tier) | Footer link; stay under 10k/day; cache |
| MeteoSwiss OGD (`VQHA80.csv`, E4, radar) | CC BY 4.0 | "Source: MeteoSwiss" (no implied endorsement) | No | No high-frequency re-downloads; show warnings unaltered |
| DWD (via Open-Meteo) | CC BY 4.0 | DWD as source (only if raw DWD data is used) | No | None while consumed through Open-Meteo |
| winds.mobi (and its providers) | API terms; code AGPL-3.0 | "winds.mobi" + provider name per station (team assumption; terms state none) | **Yes** (no monetisation) | Identifying `User-Agent`; batch station requests |
| SHV/FSVL Infotafeln + airspace API | © SHV-FSVL, all rights reserved | "© SHV-FSVL" (team assumption pending consent) | n/a (consent needed for any reproduction) | **Written consent before any public demo** |
| ParaglidingEarth | CC BY-SA 3.0 | "Site data: ParaglidingEarth (CC BY-SA 3.0)" with link (wording unverified) | No (share-alike) | Clarify whether our normalised site DB triggers share-alike |
| swisstopo / geo.admin (WMTS, height, identify) | FSDI terms + per-dataset terms | "© Data: swisstopo" (BAZL/BAFU layers per geocat.ch) | No general ban | Check dataset terms; aeronautical charts not operational |
| OpenTopoMap | CC BY-SA | "Kartendaten: © OpenStreetMap-Mitwirkende, SRTM \| Kartendarstellung: © OpenTopoMap (CC-BY-SA)" | No | Avoid heavy load |
| transport.opendata.ch / opentransportdata.swiss | Service terms | "Timetable data: opentransportdata.swiss" | No | Cache; access code only for opentransportdata.swiss APIs |
| openrouteservice | ORS terms; data ODbL (OpenStreetMap) | "© openrouteservice.org by HeiGIT, map data © OpenStreetMap contributors" | No (free plan quota) | Key in `.env`; 2,000 routes/day |
| RainViewer | Free API terms | "RainViewer" with link (requested) | **Yes** (personal/educational) | Max zoom 7; 100 req/min/IP |
| thermal.kk7.ch | CC BY-NC-SA 4.0 | Credit thermal.kk7.ch (exact wording unverified) | **Yes** | `src=` parameter; contact author before self-hosting tiles |
| OpenAIP | CC BY-NC 4.0 | Credit OpenAIP (exact wording unverified) | **Yes** | API key needed; only if coverage widens |
| Soaringmeteo | Content CC BY-NC 4.0; code GPL-3.0 | Link-out only | **Yes** | No embedding without checking |
| Paraglidable | Free key, 10 spots | Credit Paraglidable (unverified) | Not stated | Request key by email if used |
| Blitzortung | CC BY-SA 4.0, no warning use | — | Private/entertainment only | **Do not use** |
| Windy, meteoblue, burnair, XC Skies, SkySight, meteo-parapente | Commercial / unclear | — | — | Link-outs only |

Build one "Sources" component in the chat UI that lists every source used in the current answer.

---

## 15. Implementation guidelines

- Use Open-Meteo as the single forecast backend, always with explicit models: `meteoswiss_icon_ch1/ch2` for surface wind, gusts and hourly precipitation probability; `dwd_icon_d2` for 80 m and 850/700 hPa wind, `lightning_potential` and `updraft`; `gfs_seamless` for `boundary_layer_height` and `lifted_index`. Do not rely on `best_match`.
- Wrap every external call with timeouts, retries and a server-side cache keyed by (site, model, run). This also keeps Para-Oracle within the Open-Meteo limits and the winds.mobi and MeteoSwiss fair-use rules.
- Wind-sector matching is a deterministic tool function (§13). The LLM explains and visualises results; it does not compute them.
- Always pair model wind with the nearest live station at similar altitude; 1–2 km models miss local valley and thermal winds.
- Föhn module: live LUG − SMA/KLO QFF plus forecast `pressure_msl` difference, shown as a warning with the DHV/SHV caveat.
- Thunderstorm risk only from forecast fields (`lightning_potential`, CAPE, CIN, precipitation probability). No Blitzortung; MeteoSwiss lightning is not open data.
- Maps: swisstopo WMTS in EPSG:3857 with Leaflet or MapLibre; OpenTopoMap outside CH; click → geo.admin identify (`sr=4326`) for wildlife zones, reframe + height services for terrain altitude.
- Reuse `airspace_briefing.py` (SHV airspace API, DABS PDF, geo.admin) as an LLM tool and keep its disclaimer. The chat always reminds users to check DABS and NOTAM, since no free NOTAM API exists.
- Cable-car availability: link-out or manually curated field; transport.opendata.ch only for timetables.
- Paragliding-specific forecast sites have no usable open APIs: deep links in answers; Paraglidable's 10-spot API as an optional second opinion for demo sites.

---

## 16. Open questions and unresolved conflicts

- **Non-commercial guarantee:** confirm the prototype stays non-commercial (§1); several core sources depend on it.
- **SHV consent:** will the SHV grant written permission for the Infotafeln data and the airspace API in a public demo, and who on the team contacts them?
- **Coverage:** Swiss-only MVP, or the wider Alps (FR, AT, IT)? Wider coverage needs ParaglidingEarth, OpenAIP (key, CC BY-NC) and non-Swiss station sources.
- **Thresholds:** which go/no-go values (mean wind, gusts, gust spread, LPI, CAPE, föhn gradient, upper-wind lee risk) and which pilot validates them?
- **Upper-air ICON-CH:** when will Open-Meteo add ICON-CH 80 m and pressure-level winds, and when is the MeteoSwiss EDR API beta usable (still not public on 2026-11-01; the roadmap bar runs into 2027)? Until then ICON-D2 supplies winds aloft, on DWD's native grid from 1 Dec 2026.
- **Open-Meteo timeouts** (`best_match`, `forecast_days=3`, 2026-10-20): transient or not? Re-test before relying on multi-day requests.
- **meteoblue commercial terms:** current page says commercial use included, older pages say non-commercial.
- **ParaglidingEarth share-alike:** exact attribution wording, and whether a derived normalised site DB must be released CC BY-SA.
- **Live lightning:** is any source acceptable for a non-commercial student app? MeteoSwiss/Météorage is not open; Blitzortung forbids warning use.
- **Radar overlay:** render MeteoSwiss ODIM HDF5 server-side, or is RainViewer (max zoom 7, educational use) enough?
- **Poster language:** is each source PDF's language reliably known from the extraction pipeline? Mixed-language posters (e.g. "SE – SO") need per-row review.
- **winds.mobi history:** `/historic/` takes `duration` (default 3600 s) per the OpenAPI spec; a 2–3 h window for trend arrows is untested.
- **transport.opendata.ch planner switch:** the docs' History section dates the switch to the own timetable copy and the MOTIS planner to 5 Oct 2026 and describes it in present tense. Which engine answers cannot be observed from outside; `/v1` is unchanged either way, so client code is unaffected.
- **Demo launch wind sectors disagree:** SHV lists "alle" for Amisbühl unten (`Interlaken.pdf`), while ParaglidingEarth rates SE = 2 and all other octants 0 (verified live 2026-10-20). A typical example of an SHV/PGE mismatch to resolve before using it as the demo launch.
