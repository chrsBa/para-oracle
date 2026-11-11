# Data pipeline: existing scripts, outputs and next steps

_Last updated 2026-10-20. Sources: `extract_launch_site_data.py`, `airspace_briefing.py`, `scrape_hikeandfly_routes.py`, `pyproject.toml`, `uv.lock`, `.gitignore`, the files in `output/` (all counts recomputed locally on 2026-10-20 without network access), and `git log`._

Developer reference for the data code Christoph wrote (2 commits on 2026-10-15: `d21a9ef` "Initial commit: launch site scraper, airspace briefing, and outputs" and `9b0be57` "Rename user agent to para-oracle", both with a Claude `Co-Authored-By` trailer). The code has three standalone Python scripts at the repo root and their committed outputs in `output/`. It has no backend, LLM code, weather data, UI, tests or CI yet. Line references use the form `file.py:123`.

Related docs: [data-sources.md](data-sources.md) (weather, wind, sites, airspace and map sources, wind-sector matching), [generative-ui-a2ui.md](generative-ui-a2ui.md) (map-click flow), [../course/learning-material.md](../course/learning-material.md) (SpreadsheetLLM and the guide to serialising our data for the LLM).

## 1. Overview and data flow

| Script | What it does | Network | Writes |
|---|---|---|---|
| `extract_launch_site_data.py` (730 lines) | Parses launch and landing tables from SHV/FSVL "Fluggebiet" poster PDFs (DE/FR/IT) | none | `output/sites.json`, `output/startplaetze.csv`, `output/landeplaetze.csv` |
| `airspace_briefing.py` (659 lines) | Airspace briefing for one coordinate (`point`) or for every site in `sites.json` (`sites`, the static RAG corpus) | SHV airspace API, DABS, swisstopo, geo.admin | stdout, or `output/airspace/*` |
| `scrape_hikeandfly_routes.py` (139 lines) | Scrapes the Swiss hike & fly routes from hikeandfly.com | hikeandfly.com | `output/hikeandfly_routes_ch.json` / `.csv` |

```
launch-site-files/*.pdf   (gitignored, ~285 MB, not in the repo: ask Christoph)
   |
   v
extract_launch_site_data.py --> output/sites.json, output/startplaetze.csv, output/landeplaetze.csv
                                   |
                                   v  (sites with lat/lon)
airspace_briefing.py sites  --> output/airspace/sites_airspace.json
   ^ SHV airspaces + wildlife (cache/, 7 days)    output/airspace/rag_chunks.jsonl
   ^ swisstopo height, BAFU zones (not cached)    output/airspace/briefings/<id>.md   (352 files)
   ^ DABS only with --dabs (cache/, 1 h)

airspace_briefing.py point LAT LON --> stdout: Markdown or --json (DABS included by default)

hikeandfly.com/de-ch/pages/shared-routes
   |
   v
scrape_hikeandfly_routes.py --> output/hikeandfly_routes_ch.json, output/hikeandfly_routes_ch.csv
                                (no coordinates, not linked to sites.json)
```

## 2. Setup and running

**Requirements.** `pyproject.toml`: project `para-launchsite-scraper` 0.1.0 (the old name; only the user agent was renamed), `requires-python >=3.9`, dependencies `pdfplumber>=0.11.8`, `pillow>=11.3.0`, `pypdfium2>=5.14.0`, `shapely>=2.0.7`. `uv.lock` is committed. There is no `[build-system]` and no `[project.scripts]`, so the scripts are run as files, not as an installed package. `.gitignore` excludes `.venv/`, `launch-site-files/` ("Large source PDFs (285 MB)") and `cache/`; the uncommitted working-tree version also excludes `.env` and `.env.*` (except `.env.example`).

**With uv (intended).** uv is **not installed** on Lukas's machine (system `python3` is 3.14.4). Install it once:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # official installer
brew install uv                                     # or: Homebrew
```

Then, from the repo root:

```bash
uv sync                                               # creates .venv from uv.lock
uv run python airspace_briefing.py point 46.9793 8.2552 --name "Pilatus Kulm"          # Markdown
uv run python airspace_briefing.py point 46.9793 8.2552 --name "Pilatus Kulm" --json   # structured
uv run python airspace_briefing.py point 46.9793 8.2552 --date 2026-10-21 --no-dabs
uv run python airspace_briefing.py sites -o /tmp/para-airspace       # rebuild corpus into a scratch dir
uv run python scrape_hikeandfly_routes.py -o /tmp/para-hikeandfly
uv run python extract_launch_site_data.py path/to/pdfs -o /tmp/para-sites
```

**Without uv (pip fallback).** Because there is no build system, install the four dependencies directly instead of `pip install .`:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install "pdfplumber>=0.11.8" "pillow>=11.3.0" "pypdfium2>=5.14.0" "shapely>=2.0.7"
python airspace_briefing.py point 46.9793 8.2552
```

These are lower bounds, not the locked versions. The course asks for a `requirements.txt` with all packages and versions (slides p. 32). None exists yet. With uv, `uv export --format requirements.txt --no-hashes -o requirements.txt` generates one from the lock.

**CLI reference** (all default paths are relative to the script's folder, `HERE`, not to the current directory):

| Command | Arguments and options |
|---|---|
| `extract_launch_site_data.py` | `[PDF_OR_DIR ...]`: PDF files or folders (folders are globbed for `*.pdf`, not recursively). Default `launch-site-files/`. `-o/--outdir` default `output/` (`extract_launch_site_data.py:698-703`) |
| `airspace_briefing.py point` | `LAT LON` (WGS84), `--name`, `--date YYYY-MM-DD` (default today, Europe/Zurich), `--radius-km` (default 5), `--no-dabs`, `--json`, `--refresh` (ignore cached SHV/DABS data) (`airspace_briefing.py:631-655`) |
| `airspace_briefing.py sites` | `--sites` (default `output/sites.json`), `-o/--outdir` (default `output/`, writes into `OUTDIR/airspace/`), `--dabs` (include that day's DABS; the corpus then goes stale), `--date`, `--radius-km`, `--refresh` |
| `scrape_hikeandfly_routes.py` | `-o/--outdir` (default `output/`), `--delay SECONDS` (default 1.0) (`scrape_hikeandfly_routes.py:107-111`) |

> **Warning: the scripts overwrite committed files.** With the default `-o`, each script rewrites tracked files in `output/`. Point `-o` at a scratch folder while experimenting, and restore with `git restore output/` if something goes wrong.
> - `extract_launch_site_data.py` needs the gitignored `launch-site-files/` PDFs (~285 MB), which are not in the repo. Ask Christoph for them. Their download URL is not documented anywhere in the repo. The likely origin is the SHV "Fluggebiete" page, https://www.shv-fsvl.ch/fluggebiete-sicherheit/fluggebiete/fluggebiete/, whose "SHV Infotafeln" list links PDFs with the same filenames (e.g. `Adelboden_A4.pdf`, `Lenk_low.pdf`, `26_Gstaad_Web.pdf`; page checked 2026-10-20). Download date and exact file set are unconfirmed. Running the script on a subset of PDFs replaces the full dataset. On a fresh clone without the folder, a bare run treats the missing folder as one file, logs `error:`, and then writes an **empty** `sites.json` and empty CSVs over the committed ones (inference from `extract_launch_site_data.py:705-723`; not tested).
> - `airspace_briefing.py sites` makes about 2 uncached HTTP calls per site (352 sites, 8 threads, `airspace_briefing.py:602`), rewrites `output/airspace/*` and never deletes stale briefing files.

## 3. Scripts in detail

### 3.1 `extract_launch_site_data.py`

- **Purpose.** Extracts launch-site ("Startplätze") and landing-site ("Landeplätze") tables from SHV/FSVL poster PDFs. The posters vary: German/French/Italian, left- or right-aligned labels, with or without grid lines, side-by-side tables, mixed launch/landing tables (docstring, `:1-14`).
- **Input.** Local PDFs only. Filenames such as `26_Gstaad_Web.pdf`, `V2_49_Infotafel_Loveresse.pdf` and `Leukerbad (1).pdf` suggest a manual download (inference).
- **Processing.**
  1. `visible_words` (`:124-157`): gets pdfplumber words and NFC-normalises them. It then renders the page and drops words that sit on flat or empty pixels, words in mostly-invisible fonts, and overlapping duplicates.
  2. `pdfium_text_objects` / `is_clipped` (`:76-121`): drops text that a clip path hides (old table copies inside embedded maps).
  3. `decode_cids` (`:170-179`): decodes Ticino fonts that have no Unicode map.
  4. Table detection: "Name/Nom/Nome" row labels serve as anchors (`find_anchors`). Single-site tables titled with the site name use `titled_anchors` instead (`:422-457`).
  5. `parse_table` (`:470-613`) splits rows and columns. `normalize_label` (`:414-419`) maps row labels to 13 keys through the DE/FR/IT keyword table `FIELDS` (`:45-62`). **Unknown labels are kept verbatim as keys.** A repeated label is joined with `" | "` (`:586-588`).
  6. Launch or landing (`:590-608`): decided from a heading directly above the site's column (`heading_kind`), then from the label (letters mean landing, `id_kind`, `:387-389`), then from the heading above the whole table, then from a leading digit (launch). A single unnumbered site in a "Start- und Landeplätze" table goes into **both** lists (`:606-608`). Otherwise the script prints a `warning:` and drops the site.
  7. `parse_coordinates` (`:630-650`) reads DMS first, then decimal (the larger number is taken as latitude), then LV03/LV95 via `lv_to_wgs84` (swisstopo approximation, ~1 m). **Only the first coordinate pair is used.**
  8. The area name comes from the `TITLE` regex ("Fluggebiet …", "Site de vol …", `:656-670`).
- **Output.** `sites.json` (indent 2, `ensure_ascii=False`) and one CSV per kind. The CSV header is the union of all keys in first-seen order (`write_csv`, `:690-695`).
- **Errors.** `warning:`/`error:` lines go to stderr: undecidable kind, no text layer ("needs OCR"), no tables found, or a per-file exception. Processing then continues (`:610, 683-686, 713-716`). These messages are not saved anywhere.
- **Reusable functions.** `parse_coordinates(text) -> {"lat", "lon"}`, `lv_to_wgs84(east, north)`, `extract_pdf(path) -> area dict`.

### 3.2 `airspace_briefing.py`

- **Purpose.** Gives the ceiling and relevant airspaces for a point. `point` is the live query. `sites` builds the static corpus for every site with coordinates. The Markdown output's footer contains **"Not an official briefing: only AIP, DABS and NOTAM are binding"** (docstring `:1-21`, footer `:570-572`). The `--json` output has no such text, so the app must add it.
- **External services (exact URLs in code).**

| Source | URL | Cache | Code |
|---|---|---|---|
| SHV/FSVL airspaces and wildlife agreements (GeoJSON; docs at https://airspace.shv-fsvl.ch/doc) | `https://airspace.shv-fsvl.ch/api/v2/geojson/airspaces`, `…/wildlife` | `cache/shv-*.json`, 7 days (`SHV_MAX_AGE`) | `:50-51, 317-330` |
| DABS for today and tomorrow (PDF; per code comments `:52, 281`, reissued 09:00, 13:00, 16:00 LT and tomorrow's published at 16:00 LT; unverified, see [data-sources.md](data-sources.md) §9) | `https://www.skybriefing.com/o/dabs?today`, `?tomorrow` | `cache/dabs-<date>.pdf`, 1 h (`DABS_MAX_AGE`) | `:52, 249-259` |
| DABS archive for past dates (highest version N wins) | `https://airspace.shv-fsvl.ch/dabs-archive/YYMMDD/N` | `cache/`, kept | `:260-275` |
| swisstopo terrain height | `https://api3.geo.admin.ch/rest/services/height?easting=…&northing=…&sr=2056` | **none** | `:112-117` |
| BAFU Wildruhezonen and federal wildlife reserves | `https://api3.geo.admin.ch/rest/services/api/MapServer/identify`, layers `ch.bafu.wrz-wildruhezonen_portal`, `ch.bafu.wrz-jagdbanngebiete_select` | **none** | `:53-57, 120-140` |

- **Processing.**
  1. `Airspace(refresh, date)` loads the SHV GeoJSON and keeps the features valid on `date` (`valid_on`). It projects them to LV95 and indexes them in a shapely `STRtree` (`:317-339`).
  2. `brief()` finds the airspaces overhead and within the radius. It converts limits to m AMSL: AGL via terrain height (only for airspaces overhead), FL via the standard atmosphere, Alt2 "whichever is higher" (`limit`, `alt_to_m`, `:146-190`).
  3. `status_of` (`:342-370`) assigns each airspace one status: informational, replaced by local agreement, glider sector (W, informational), DABS-activated (active windows if a DABS was parsed), HX, MIL ON, radio-only (FIZ/RMZ), or active.
  4. The permanent ceiling is the lowest floor of an always-active limiting airspace. Conditional ceilings (HX, DABS, MIL ON) are listed when they lie below it (`:440-451`).
  5. The briefing also adds wildlife agreements, other DABS/NOTAM items within the radius (`dabs_other`) and BAFU ground zones at the point.
- **Library use from a backend** (no network on import; the repo root must be on `sys.path`):

```python
import datetime as dt
from airspace_briefing import Airspace, brief, to_markdown, dabs_for

aspace = Airspace(date=dt.date(2026, 10, 21))   # SHV data via cache/ (7 days); build once per date, reuse
b = brief(46.9793, 8.2552, aspace=aspace, radius_km=5, dabs="auto", ground=True, name="Pilatus Kulm")
b["summary"]["ceiling"]   # {"m", "text", "by"} or None
md = to_markdown(b)       # human-readable, with the disclaimer footer
```

  Other functions: `dabs_for(date, refresh=False)`, `parse_dabs(path)`, `wgs84_to_lv95(lon, lat)` (note the argument order), `terrain_m(e, n)`, `ground_zones(lat, lon)`, `slug(s)`. Caveats:
  - Each `brief()` call makes 2 uncached HTTP calls (terrain and ground zones; `ground=False` skips the second).
  - `dabs="auto"` fetches the DABS, which exists only for today and tomorrow (plus the archive for past dates). For any later date, DABS areas show "status unknown". With `"auto"`, every `brief()` call reads and parses the DABS PDF again; for many points, call `dabs_for(date)` once and pass the result as `dabs=` (`:396-400`).
  - `Airspace()` raises if the SHV API is unreachable and the cache is missing or older than 7 days.
  - The corpus run shares one `Airspace` across 8 threads, so read-only sharing appears safe (inference).

### 3.3 `scrape_hikeandfly_routes.py`

- **Purpose.** Reads the "Schweiz" group of `https://hikeandfly.com/de-ch/pages/shared-routes` (`:24`) and fetches every route page, normalised to `https://hikeandfly.com/de-ch/pages/<slug>` (`:118`).
- **Parsing.** `FIELDS` (`:28-36`) maps the labelled lines `Höhe`, `Beginn`, `Landung`, `Startrichtung`, `Höhenunterschied Wanderung` and `Höhenunterschied Flug` (with the variant `Höhendifferenzflug`) to English keys. `*_m` values are parsed to int. The raw text is kept as `*_raw` when it holds several numbers or none can be parsed (`:94-98`). Unknown labels would be kept verbatim (`:93`). The script also takes the photo credit (`📷 von …`) and the first `<img>`.
- **Politeness.** UA `para-oracle/0.1 (personal research; polite, 1 request/s)`, 1 s delay, stdlib only. It exits with `SystemExit` if the "Schweiz" section is missing (layout change). A failed route is stored with an `error` key.
- **Reusable functions.** `swiss_route_links(html)`, `parse_route(html, name, url)`, `metres(text)`.

## 4. Output schemas and counts

Raw counts include the 5 duplicate PDFs. "Dedup" counts exclude them (section 5, issue 1).

| File | Size | Records |
|---|---|---|
| `output/sites.json` | 183,638 B | 73 areas: 220 launches (213 with lat/lon), 145 landings (139). Dedup: 68 areas (65 with sites), 197 launches (190), 127 landings (121) |
| `output/startplaetze.csv` | 67,723 B | 220 rows × 18 columns |
| `output/landeplaetze.csv` | 46,617 B | 145 rows × 24 columns |
| `output/hikeandfly_routes_ch.json` / `.csv` | 32,057 / 18,332 B | 73 routes, 0 errors |
| `output/airspace/sites_airspace.json` | 1,375,453 B | 352 briefings |
| `output/airspace/rag_chunks.jsonl` | 830,291 B | 352 lines |
| `output/airspace/briefings/*.md` | | 352 files, 1:1 with the chunk ids |

### 4.1 `sites.json`

`list[Area]`. Each `Area` is `{source: PDF filename, fluggebiet: area name or null, startplaetze: [Site], landeplaetze: [Site]}`. A `Site` is a flat dict. Every value is a string except `lat`/`lon` (float or null). A key exists only if the poster has that row, and values may be `""`.

| Key | Meaning | Example values | Fill (dedup launches / landings) |
|---|---|---|---|
| `name` | label + name, often with altitude | `"1 Wispile Ost, 1930 m"`, `"A Kriens, 502 m"` | 197 / 127 |
| `coordinates` | raw text (310 decimal, 34 DMS, 8 LV03/LV95 across all 365 records; every present string was parsed) | `"46.4370, 7.2935"`, `"46°29‘20,40“N/7°33‘44,28“E"`, `"588 950 / 176 700 852 m/M"` | 190 / 121 |
| `lat`, `lon` | WGS84, always present | `46.437`, `7.2935` | 190 / 121 non-null |
| `wind` | suitable wind or launch direction, raw | `"SW-NW"`, `"Süd, Südwest"`, `"Ouest / SudSudOuest"`, `"alle"` | 197 / 15 |
| `difficulty` | raw | `"Leicht"`, `"Facile"`, `"Mittel \| Moyen"` | 188 / 117 |
| `category` | glider type | `"Gleitschirm"`, `"Parapente + Delta"`, `"GS"` | 130 / 81 |
| `access`, `active` (season), `remarks` | free text | `"Ganzjährig"`, `"Toute l’année"` (both `active`) | access 181 / 82, active 151 / 90, remarks 145 / 100 |
| `altitude`, `hazards`, `restrictions`, `landing_pattern`, `rules` | free text, sparse | `"2173 MüM"`, `"Linksvolte"` | altitude 19 / 10, landing_pattern – / 25 |
| unrecognised labels | verbatim row labels | `Kosten`, `Zu beachten`, `Informationen`, `Feu`, `Landeplatz`, `Faltplatz`, `Parkplätze`, `Case Postale 50 \| 1844 Villeneuve \| +41 79 …` | non-empty in 1–8 dedup records each |

### 4.2 `startplaetze.csv` / `landeplaetze.csv`

These are flat copies of `sites.json` with `source` and `fluggebiet` prepended. They have no embedded newlines.
- Launch header (18 columns): `source, fluggebiet, name, category, coordinates, access, difficulty, wind, hazards, lat, lon, remarks, active, Kosten, altitude, Zu beachten, Informationen, Feu`.
- The landing header (24 columns) has all of these except `Feu`, plus `landing_pattern, restrictions, rules, Landeplatz, Faltplatz, Parkplätze` and the stray `Case Postale 50 | 1844 Villeneuve | +41 79 …`.

### 4.3 `hikeandfly_routes_ch.json` / `.csv`

73 routes. Fields: `name`, `url`, `height_m` (int, 947–4190), `start` (the trailhead, the page's "Beginn"), `landing`, `launch_direction` (e.g. `"SW, W, NW"`; `"360°"` 5×), `hike_gain_m` (172–2601), `flight_gain_m` (488–2649), `image_url` (all on `cdn.shopify.com`), `photo_credit` (49), `flight_gain_m_raw` (2: Hochstollen `"1986m (Giswil), 1886m (Meiringen)"`, Schwalmis `"1472m, 1811m"`). **There are no coordinates.** Example: `{"name": "Abgschütz", "height_m": 2244, "start": "Melchsee-Frutt", "landing": "Stöckalp", "launch_direction": "E, SE", "hike_gain_m": 324, "flight_gain_m": 1164, …}`.

### 4.4 `airspace/sites_airspace.json`

A list with one `brief()` result per site that has coordinates. Duplicates are included: 352 = 213 launches + 139 landings. Without the duplicate-PDF briefings there are 311, at 304 distinct coordinate pairs.
- `query`: `{name, lat, lon, lv95: [E, N], terrain_m, date, radius_km, fluggebiet, source, kind}`
- `summary`: `{ceiling: {m, text, by} | null, conditional_ceilings: [{m, text, by, when}], radio_required: [], dabs_active_overhead: []}`
- `overhead[]`, `nearby[]`: `{name, type, type_name, class, lower: {m, text}, upper: {m, text}, status, limiting, frequency, callsign, info, [inactive_type], [dabs], [distance_km, direction]}`
- `dabs_other[]`, `wildlife[]` (`{name, type, lower, upper, info, inside, [distance_km]}`), `ground_zones[]` (`{kind, name, status, period, rules[]}`), `sources` (`shv_airspaces`, `shv_wildlife`: `{url, fetched_utc, features}`; `dabs`)

Example summary (`1 Ruogig 1870m`): ceiling 3950 m by `AWY A9.2` ("3950 m STD (FL130)"). Conditional ceiling 2750 m by `LSR39C STOOS` "when activated by DABS".

**Corpus facts.**
- **Date and sources.** Every record is dated **2026-10-15** with a 5 km radius. The SHV data was fetched `2026-10-15T14:51+00:00`, with 353 airspace and 51 wildlife features valid that day. **DABS is not included**: `sources.dabs` is `null` and `dabs_other` is empty in all 352.
- **Ceilings.** The permanent ceiling ranges from 1350 to 4550 m AMSL. 226 records sit at 4550 m (FL150). The lowest is 1350 m (Beggingen and Ob Lucken, TMA/LSR70AT Schaffhausen West). One record has no ceiling: Parusciana, because of a bad coordinate (issue 5).
- **Conditional ceilings and radio.** 266 records have conditional ceilings, with 226 MIL ON, 116 DABS and 50 HX entries. 2 require radio: FIZ Samedan at Muottas Muragl and Punt Muragl.
- **Wildlife and ground zones.** 73 records have a wildlife agreement within 5 km, none with the site inside it. 8 records have a BAFU Wildruhezone at the point; the other 344 have `[]`.
- **Airspace entries by type:** CTA 703, W 383, TMA 275, R 210, Airfield 204, AWY 112, CTR 112, Heliport 109, Q 16, FIZ 4, RMZ 3.

### 4.5 `airspace/rag_chunks.jsonl` and `airspace/briefings/*.md`

Each line is `{id, text, metadata}`.
- `id`: `slug("<pdf-stem>-<kind>-<site name>")`, e.g. `210928-eggberge-startplaetze-1-ruogig-1870m`. All 352 ids are unique. 2 ids are cut off at the 80-character limit (`airspace_briefing.py:579-580`).
- `text`: the same Markdown as `briefings/<id>.md`, 647–4154 characters (median 1701, total 622,676).
- `metadata`: `{fluggebiet, site, kind, lat, lon, terrain_m, ceiling_m, conditional_ceilings, airspaces[], date, source}`. `date` is `null` because `--dabs` was not used (`:616`), although the Markdown says "Date 2026-10-15".

## 5. Data-quality issues

1. **Duplicate PDFs.** `Leukerbad (1).pdf`, `Leukerbad (2).pdf`, `Marbach (1).pdf`, `Rigi (1).pdf` and `ValDeBagnes (1).pdf` have the same content as their originals. They add 23 launches, 18 landings and 41 briefings (`valdebagnes-1-…` 13, `leukerbad-1-…`, `leukerbad-2-…`, `marbach-1-…`, `rigi-1-…` 7 each).
2. **Overlapping posters.** There are 18 cross-poster pairs within 300 m.
   - `Jaman_A4`, `Noville_low` and `Rocher_de_Naye` repeat Jaman, Rochers de Naye, Sonchaux, Les Pléiades, Rennaz, Chailly and Blonay at 0–250 m apart. Altitudes differ (`"2042m"` vs `"*1980m"`) and so do names (`"B Rennaz (375m)"` vs `"A Villeneuve - Noville (375m)"`).
   - `Frutigen_V2019` "3 Niesen" matches `Niesen.pdf` "Süd"/"West". `Stockhorn_A4` "5. Niesen" has no coordinates.
   - "Brunnen, Bristenstrasse" is in both `Fronalpstock` and `Urmiberg`.
3. **Empty or partial areas.** `Kandersteg_A4`, `Monthey_A4` and `Ollon_A4` yield `fluggebiet: null` and 0 sites. The cause (no text layer or no table detected) is unknown because stderr was not saved. `Frutigen_V2019`, `Pizol` and `V2_49_Infotafel_Loveresse` have no landings.
4. **Missing coordinates (13 records).** These are all 7 launches and 4 landings of `Stockhorn_A4` (no `coordinates` key was extracted, so the poster probably has no coordinate row; inference), Klewenalp "B Acro / SiKu, 770 m", and one Raimeux landing (see issue 6).
5. **Wrong coordinates.** Across the 188 dedup briefings (launches and landings) with an altitude in the name, the median difference between the name altitude and swisstopo `terrain_m` is 1 m. Only 5 differ by more than 150 m, and all 5 are errors:
   - `Lenk_low` "2 Metschstand, 2100 m" (terrain 1580), "3 Seewlen" (1841), "A Lenk-Dorf, 1065 m" (791) and "B Lenk-Metschbahn, 1073 m" (773) lie at about 46.95 N / 8.52–8.55 E, near Lake Lucerne and roughly 100 km from Lenk. Launch 1 is written lon-first (`"7.4143, 46.4348"`); the larger-number rule handles it.
   - `Parusciana` `"45.2415°/9.0541°"` lies in Italy (terrain 90 m vs 1218 m), probably a 45/46 typo, since its landing is at 46.2270. Its briefing therefore wrongly reports no controlled airspace.
   - Only Parusciana falls outside a Swiss bounding box, so a bounding-box check alone misses Lenk. Whether the posters or the extraction caused these errors cannot be checked without the PDFs.
6. **Cell bleed and mis-assignment.**
   - `ChaumontNord`: difficulty is `"Volte à droite Difficile Interdiction par vents du sud-ouest"`, access is `"de rouler Voiture"`, and the landing name is `"A Savagnier, 822 m vents de"`.
   - `Urmiberg` landing: the wind field holds a landing pattern (`"Linksvolte bei West-Seewind. …"`).
   - `Mauborget_low` landing: the wind field reads `"- Eviter de circuler sur le tronçon…"`.
   - `Uetliberg`: the wind field contains `"www.meteoschweiz.ch (Uetliberg Turm)"`.
   - Raimeux landings are whole sentences (`"Pas d’atterrissage officiel, choisir un champ fauché…"`).
   - `Disentis`: a second coordinate pair is ignored ("2 Lai Alv", landings "1 Sax Lodge" / "1 Wiese Sax", which share one coordinate string).
7. **Stray columns from unrecognised labels.** `Kosten` (Balsthal), `Zu beachten` (Hohwacht), `Informationen` and `Parkplätze` (Studnerberg-Margelchopf), `Feu` (Raimeux), `Faltplatz` (Euthal), `Landeplatz` (Disentis), and `Case Postale 50 | 1844 Villeneuve | +41 79 …` (Jaman_A4; phone digits elided here). The last one is an address line read as a label; its values are rescue numbers.
8. **Wind notation is inconsistent and safety-critical.**
   - **Variety.** The 220 launch records hold 129 distinct wind strings (140 across all records with wind). Separators in the 197 dedup launches occur as `-` 89×, `,` 60×, `–` 16×, `/` 12×, `;` 8× and `|` 3×. Formats range from abbreviations to German, French and Italian words (`"Süd, Südwest"`, `"Ouest / SudSudOuest"`, `"Sud-ovest; Südwest"`), degrees (`"NO – O (80 – 120 Grad)"`), `"alle"`, `"Alle ausser NW"`, `"schwachwindig"`, local wind names (`"Bise NO-O"`, `"Talwind SW-NW"`) and prose.
   - **O/NO/SO depend on language.** In German, O = Ost (E), NO = NE and SO = SE. In French and Italian, O = Ouest/Ovest (W), NO = NW and SO = SW. Misreading this recommends a tailwind launch. Examples: `ValDeBagnes` (FR) `"O"`, `"NO"`, `"SE – SO"`; `ChaumontNord` (FR) `"NO"`; `Marbach` (bilingual) `"W NW N | O NO N"`, meaning West both times; `Pilatus` (DE) `"O"` = East. 51 dedup launch records on 22 posters contain an O/NO/SO token, and each needs a language decision.
   - **Lost context.** Hike&fly mixes systems (`"N, NE, O, SE, S, NW"`). The original row label (Windrichtung, Startrichtung, Orientation, Exposition…) is lost in normalisation.
9. **Mixed languages and spellings.**
   - Difficulty has 45 distinct strings on launches (64 overall): Leicht, leicht, Einfach, Mittel, Schwer, Schwierig, Facile, Moyen, Difficile, Medio, Exigeant, bilingual joins (`"Mittel | Moyen"`, `"Facile; Einfach"`) and conditional prose.
   - Category includes the source typo "Gleitschrim" (11 dedup records, 17 raw), GS, Parapente and Parapendio.
   - Season values include "Ganzjährig", "Toute l’année" and "Vedi orari…".
10. **Altitude is mostly embedded in strings.**
    - The separate `altitude` field exists for only 19 launches and 10 landings (dedup). The altitude appears in the name for 116 of 197 launches, and somewhere in the record for 159.
    - Formats: `", 1930 m"`, `"(1758m)"`, `"*1980m"`, `"1474 m ü. M."`, `"1100 m.ü.M."` inside `coordinates`, `"2173 MüM"`, `"1180 mètres"`.
11. **Inconsistent name labels.**
    - Prefixes include "1", "1.", "1:", "1.1", "8, 9" (several launch numbers, Lenzerheide), "SP1", "A", "A.", "A:", "LP1", or nothing (21 dedup records). `Niesen.pdf` names its launches only "Süd" and "West".
    - Some names carry extra text such as "(nicht auf der Karte)", "(Sommer)" or "GS/Delta".
12. **Area names.** Examples: `"d´Evolène"` (the title regex misses `´`), `"Site de vol Bözingenberg"`, `"Ruogig/Eggberge/Haldi"`, and `"Zug"` for Zugerberg.
13. **Hang-glider-only or mixed launches are not flagged.** Examples: "3 Deltastartrampe" (Goms), "3. Deltarampe" (Rotenflue), "3 Delta" (Marbach), and category "Delta (Parapente difficile)" (Loveresse).
14. **Same record in both lists.** "Herlisberg, 707 m" is one site that appears as both launch and landing, which gives 2 briefings.
15. **Stale and inconsistent dates.** The airspace corpus is fixed to 2026-10-15 (validity filter and SHV fetch) without DABS, NOTAM or seasonal validity changes. `metadata.date` is `null` while the Markdown shows the date.
16. **Lossy ids.** `slug()` replaces each run of characters other than `a-z0-9` (umlauts and accents included) with `-` ("Bürglen" → `b-rglen`, "Rütti" → `r-tti`) and truncates at 80 characters. The ids are still unique today, but a collision would silently overwrite a briefing file.
17. **Hike&fly limitations.**
    - There are no coordinates, and the routes are not linked to `sites.json`. `start` is a trailhead or lift, not a launch.
    - **Since 2026-11-05** `app/backend/scripts/build_hikeandfly_sites.py` places each route's launch by matching its `name` and `height_m` to swisstopo's search and height service near the geocoded trailhead (within 20 km, ±150 m), or to the only exact-name place anywhere within ±50 m. Output: `app/backend/para_oracle/data/hikeandfly_sites.json`, with the matched place and canton. Unmatched routes stay without coordinates and the agent never proposes them. The matches are a best effort (team assumption); review them before relying on them.
    - `launch_direction` writes O for Ost among English letters (`"N, NE, O, SE, S"`), so the agent reads O as E for this source only (`parse_wind(..., o_means="E")`).
    - Some fields are prose (Diechterhorn: `launch_direction` `"E oben am Triftgletscher oder Diechterlimi SW, W"`).
    - `flight_gain_m` keeps only the first of several numbers.
18. **Personal data in free text.** Some `remarks` contain private names and phone numbers, such as a landowner's payment contact on the Herlisberg poster. Filter these before showing remarks in the app or to the LLM, and clarify redistribution rights (section 8).

## 6. Code conventions for new code

These conventions describe the existing **data scripts**. Follow them for new data scripts. The chat back end and front end (e.g. FastAPI with Pydantic and type hints, React/TS) will need their own conventions; that decision is still open (record it in [meetings.md](meetings.md)).

- **Layout.** Use standalone CLI scripts at the repo root. Give each a module docstring with `Usage:`; its first line becomes the argparse description. Define `HERE = Path(__file__).resolve().parent` and make all default paths relative to it, with `-o/--outdir` defaulting to `HERE / "output"`. Put `main()` under `if __name__ == "__main__":`.
- **Style.**
  - English identifiers, comments and docstrings.
  - Small functions, plain dicts and lists (the only class is `Airspace`), f-strings, no type hints.
  - Section separators of the form `# ---------------------------------------------------------------- name`.
  - UPPER_CASE constants at the top for URLs, max ages and field maps.
- **Keys.** The German domain keys come from the posters (`fluggebiet`, `startplaetze`, `landeplaetze`, `KINDS`). Other fields use English snake_case with unit suffixes (`height_m`, `terrain_m`, `radius_km`, `fetched_utc`, `times_utc`).
- **HTTP.** Use stdlib `urllib.request` only, with UA `para-oracle/0.1 (<purpose>)`, timeouts of 15–30 s, and a 1 s delay when scraping.
- **Caching.** Store fetched data in `cache/` via `cached(name, url, max_age, refresh)`, with mtime staleness and atomic writes (`.tmp` then `replace`, `airspace_briefing.py:78-87`). Provide a `--refresh` flag.
- **Errors.** Use no logging framework. Print progress to stdout and problems to stderr with `warning:` / `error:` prefixes. Catch per-item exceptions and continue. Make network lookups degrade to `None` or `{"error": …}` instead of crashing.
- **Output.**
  - JSON with `ensure_ascii=False` (indent 2, or 1 for large files).
  - CSV via `DictWriter`, with the header as the union of keys.
  - Generated outputs are committed.
  - Airspace output must carry the "not an official briefing" disclaimer (today only the Markdown output does; `--json` does not).
- **Tooling.** Manage dependencies with uv (`pyproject.toml` + `uv.lock`). There is no formatter or linter config.
- **Suggested additions** (not current practice): pass `encoding="utf-8"` to every `read_text`/`write_text`, since the current calls rely on the locale default (an issue on Windows; inference). Default to a scratch output dir in tests.

## 7. Gaps and suggested next steps for the chat app

**Missing today:**
- Backend or API, LLM integration (prompts, tool schemas, agent loop), and **weather data** (wind at launch altitude, gusts, rain, thunderstorm, foehn/bise; see [data-sources.md](data-sources.md)).
- Chat UI, map and A2UI rendering.
- Tests, README and CI.
- A normalised, deduplicated site model, geocoding for hike&fly routes, and documentation of where the PDFs come from.

### 7.1 Normalisation layer (proposal)

Add a script, e.g. `normalise_sites.py`, that writes `output/sites_clean.json` (or SQLite) for the app and the LLM to read instead of the raw files:

| Field | Rule |
|---|---|
| `site_id` | Stable id. Reuse the RAG slug so sites join to `rag_chunks.jsonl`. Map it to a short alias (`L001` launch, `LZ001` landing) for LLM context, as in the serialisation guide |
| dedup | Drop the 5 duplicate PDFs. Cluster same-kind sites within about 300 m across posters into one record with `also_in: [source…]`. Store Herlisberg-style launch+landing sites once with `kinds: [launch, landing]` |
| `alt_m` | Parse from `altitude`, `name` or `coordinates` (formats in issue 10). Record `alt_source` |
| coordinate check | Flag `coord_suspect` when a point is outside Switzerland or \|`alt_m` − `terrain_m`\| > 150 m. On today's data this flags exactly Lenk (4) and Parusciana. Never auto-correct. |
| `wind_sectors` | 16-point compass list and/or degree ranges. Keep `wind_raw` alongside. **Language-aware O/NO/SO**: split bilingual strings on `" \| "` and decide the language per segment from the poster language and the presence of W/SW/NW. When the language cannot be decided, set `wind_ambiguous: true` and do not guess. Treat "alle" and 360° as omnidirectional. Keep "Alle ausser NW" as an exclusion |
| `difficulty_level` | easy / medium / hard (+ raw text). Conditional prose stays raw |
| flags | `paraglider_ok`, `hangglider_only` (issue 13), season (year-round / summer / winter) |

### 7.2 Tools for the LLM (function calling)

This table is the **canonical proposed tool list**. Other docs and `CLAUDE.md` use these names; change them here first.

| Tool | Backed by |
|---|---|
| `search_sites(region \| text, wind_from_deg, difficulty, kind)` | `sites_clean` filtered in code. Returns a compact shortlist of 10–20 rows |
| `nearest_sites(lat, lon, radius_km, kind)` | Haversine over `sites_clean` |
| `get_site(site_id)` | Full record plus the landings in the same area and `source` (poster PDF) for citation |
| `get_airspace(lat, lon, date)` or `get_airspace(site_id)` | `airspace_briefing.brief()` live, with DABS for today or tomorrow, or the static briefing by id. The static corpus is a 2026-10-15 snapshot without DABS |
| `get_forecast(lat, lon, date, altitude)` | New. Source to be decided ([data-sources.md](data-sources.md)) |
| `find_hikeandfly(...)` | `hikeandfly_routes_ch.json`, after geocoding or manual matching to sites |

Wind matching: convert the forecast wind direction (where the wind comes from) at launch altitude to a sector. A launch fits when that sector is in `wind_sectors`. Add a speed and gust threshold and flag foehn and bise. Look up airspace briefings by `site_id` or coordinates, not by embedding similarity, since they are templated. Semantic search only makes sense over the multilingual free text (`remarks`, `access`, `landing_pattern`), with a multilingual embedding model. A map click returns `site_id` (or lat/lon) to the agent as a structured action ([generative-ui-a2ui.md](generative-ui-a2ui.md)).

### 7.3 Serving the data compactly

See the serialisation guide in [learning-material.md](../course/learning-material.md) (section on applying SpreadsheetLLM to Para-Oracle). Its measurements are chars/4 estimates; re-measure with the real tokenizer.
- **Sizes.** `startplaetze.csv` is ~16.6k tokens raw but ~3.5k as a compact 7-column pipe table (id, name, lat, lon, alt_m, wind, diff). `sites_airspace.json` is ~344k tokens and must never go into a prompt. A single briefing chunk averages ~442 tokens (max ~1,038), which is fine for a detail step.
- **Rules.**
  - Filter in code and send the smallest slice. Use header-once tables for uniform records and JSON only for nested data, without nulls or empties.
  - Use two stages: a shortlist first, then exact values for the chosen site.
  - Refer to ids and keep presentation-only fields (image URLs, photo credits, PDF names) out of the context.
  - Fix the wind-language ambiguity in code, not in the prompt.
- **Safety in prompts.** The LLM cites `source`, never invents coordinates or wind sectors, and always shows the briefing date plus the "not official, check DABS/NOTAM" disclaimer.

### 7.4 Tests to write first

There are no tests yet. Good first unit tests:
1. `parse_coordinates`: DMS with `‘“` quotes, decimal in both orders (`"7.4143, 46.4348"`), comma decimals, LV03 (`"588 950 / 176 700"`), LV95, two pairs (first wins).
2. `lv_to_wgs84` and `wgs84_to_lv95` round trip on a known point.
3. The wind normaliser with the cases from issue 8: `ValDeBagnes` `"SE – SO"` = SE…SW, `Marbach` `"W NW N | O NO N"` = W, NW, N, `Pilatus` `"O"` = E, `"alle"`, `"Alle ausser NW"`, `"NO – O (80 – 120 Grad)"`.
4. `alt_to_m`/`limit`: FL, ft AGL with and without terrain, Alt2 "whichever is higher", NOTAM.
5. `status_of` and the ceiling selection on small synthetic features.
6. `parse_dabs` on a saved DABS PDF fixture.
7. `slug` (non-ASCII, 80-character cut).
8. `parse_route`/`metres` on a saved hike&fly HTML page.
9. A regression check on output counts (73 / 220 / 145; 352 briefings) and on the coordinate sanity flags.

### 7.5 Smaller code fixes (suggestions)

- Make `extract_launch_site_data.py` fail when an input path does not exist instead of writing empty outputs.
- Save the stderr warnings to a log in `output/`.
- Delete stale briefing files, or write the corpus to a temp dir and swap it in.
- Cache terrain and ground-zone lookups.
- Rename the project in `pyproject.toml` to `para-oracle`.
- Add a README and run instructions, and a `requirements.txt` via `uv export`.

## 8. Open questions for Christoph

1. Where exactly were the poster PDFs downloaded (URL, date)? Can they be shared (~285 MB): shared drive, Git LFS, or a download script?
2. Should the duplicate PDFs be deleted and the outputs regenerated? Can overlapping posters (Jaman/Noville/Rochers de Naye, Niesen, Brunnen) be merged?
3. Are the Lenk_low and Parusciana coordinates wrong on the posters themselves, or is this an extraction error?
4. Why did Kandersteg_A4, Monthey_A4 and Ollon_A4 yield nothing: no text layer (OCR needed) or no detected table? Do you still have the stderr output?
5. Does `wind` mean "suitable wind from" or "launch faces"? Should the original row label be preserved?
6. Are the static airspace corpus and its 352 committed `.md` files meant for the app, or should the backend always call `brief()` live for the flight date? Should outputs stay in git or be regenerated?
7. Redistribution: may poster content, SHV airspace data and hikeandfly.com texts and images be shown in the app, or only used in the private seminar prototype?
8. For the backend stack decision ([meetings.md](meetings.md)): should these scripts become an importable package (a `[build-system]` and a package layout) so a Python backend can import `brief()` directly?
