# Generative UI for Para-Oracle: A2UI reference and recommended architecture

_Last updated 2026-10-20 (course-fit note: 2026-11-13). Sources: A2UI site and repo (a2ui.org; github.com/a2ui-project/a2ui: spec v0.9.1, v1.0 evolution guide, React renderer README, roadmap, samples), npm registry and PyPI (versions checked 2026-10-20), Claude platform docs, framework docs linked inline, course slides `course-material/slides/prompt-engineering-uzh-2026_slides-part-1.pdf` (cited as "slides p. N"), team meeting notes ([meetings.md](meetings.md)), repo code (`airspace_briefing.py`)._

How to build Para-Oracle's interactive in-chat UI (clickable map of launch sites, forecast charts, choice widgets) with the A2UI protocol: what A2UI is, how its messages and custom components work, how to drive it from Claude, what the alternatives are, and a proposed architecture and plan on the course timeline.

Markers used below: **Sketch** = code written from the documented APIs, never run. **(unverified)** = check before relying on it. **(check current docs)** = fast-moving facts such as prices and API limits. **(inference)** = derived, not stated by a source.

> **Decision status (2026-10-20)**
> - **A2UI is the team's stated choice.** Meeting #1 (15.10.2026) recorded "Interactive UI with a defined set of elements" and "Protocol: A2UI" ([meetings.md](meetings.md)).
> - **Everything in section 11 is a proposal pending team agreement**: front-end stack, Python back end, model, decision-gate date and work split. Suggested venue: meeting #2 (Wed 21.10.2026). Nothing has been built yet.
> - Course fit (updated 2026-11-13): our task area is Task Area 3 "Generative User Interfaces" (slides p. 90, per Lukas; key reading: Kyungho Lee 2025, "Towards a Working Definition of Designing Generative User Interfaces", DIS '25 Companion). The in-chat generative UI is therefore the core of the project, not a side feature (inference). Earlier this note assumed Task Area 4 "Open".

---

## 0. TL;DR

- **A2UI is usable but early-stage and fast-moving.** The current production spec is **v0.9.1**; **v1.0 is a release candidate** ([a2ui.org](https://a2ui.org), [v1.0 README](https://github.com/a2ui-project/a2ui/blob/main/specification/v1_0/README.md)). The repo README still says "Early stage public preview" and "Expect changes" ([repo](https://github.com/a2ui-project/a2ui)). npm packages ship often: `@a2ui/react` 0.14.0 was published 2026-10-17 ([npm](https://registry.npmjs.org/@a2ui/react)).
- **The repo moved.** `github.com/google/A2UI` redirects to **`github.com/a2ui-project/a2ui`** (Apache-2.0, about 16.8k stars on 2026-10-20).
- **There is an official React renderer** (`@a2ui/react` + `@a2ui/web_core`, v0.9 entry point `@a2ui/react/v0_9`), "Stable" for v0.8 and v0.9.1, "Planned" for v1.0 ([renderers reference](https://a2ui.org/reference/renderers/)).
- **Custom components are first-class.** Each one is described in a JSON-Schema catalog (agent side) and implemented in React with a Zod schema plus `createComponentImplementation` (client side). The interactive map is a custom component; the repo's `rizzcharts` sample already has custom `GoogleMap` and `Chart` components ([React README](https://github.com/a2ui-project/a2ui/blob/main/typescript/renderers/react/README.md), [rizzcharts catalog](https://github.com/a2ui-project/a2ui/blob/main/samples/community/agent/adk/rizzcharts/catalog_schemas/0.9/rizzcharts_catalog_definition.json)).
- **"Click on the map to answer" in v0.9:** the map writes the clicked site into the surface data model through an auto-generated setter, then fires an `Action`. The renderer resolves the action's `context` paths and sends an `action` message (`name`, `surfaceId`, `sourceComponentId`, `timestamp`, `context`) to the agent ([actions concept](https://a2ui.org/concepts/actions/), [universal components guide](https://a2ui.org/guides/authoring-universal-components/)).
- **Proposed approach: "A2UI with server-side templates".**
  - Front end: React + Vite + TypeScript with the A2UI React renderer and one small Para-Oracle catalog (basic components plus `LaunchSiteMap` and `ForecastTimeline`).
  - Back end: Python FastAPI running a Claude tool-use loop. Data tools wrap the existing repo outputs. A few small, strictly typed "UI tools" are turned into A2UI JSON by deterministic server templates (the "fixed schema" pattern).
  - LLM-composed A2UI layouts are a stretch goal (and a prompt-engineering experiment for the paper).
  - Fallback: the same typed UI tools rendered by plain React components (DIY). Decide at the go/no-go gate (proposed Fri 06.11.2026).

## 1. What A2UI is

- A JSON format for **agent-generated, updatable UIs** plus a set of renderers. The agent sends a declarative description of UI intent; the client renders it with its own native components. README tagline: "safe like data, but expressive like code" ([repo README](https://github.com/a2ui-project/a2ui)).
- Created by Google, with contributions from CopilotKit and the open-source community; Apache 2.0 ([a2ui.org](https://a2ui.org)).
- **Design goals** ([a2ui.org](https://a2ui.org), [repo README](https://github.com/a2ui-project/a2ui)):
  - Security: the client renders only components from a pre-approved **catalog**; no code is executed.
  - LLM-friendly: flat JSON that can be streamed and updated incrementally.
  - Framework-agnostic: the same messages render in Lit, Angular, React, Flutter and others.
  - Progressive rendering while the stream is still arriving.
- **Position in the stack:** A2UI is the UI *format* (payload). AG-UI is a *transport* (pipe) between agent and UI; A2A is agent-to-agent transport. MCP Apps ship pre-built HTML in sandboxed iframes instead ([ecosystem comparison](https://a2ui.org/introduction/agent-ui-ecosystem/)).
- **Adopters listed by the project:** production deployments Google Opal, Gemini Enterprise, Flutter GenUI SDK and Google ADK; partner integrations AG-UI/CopilotKit and AG2; community projects such as json-render ([A2UI in the world](https://github.com/a2ui-project/a2ui/blob/main/docs/public/ecosystem/a2ui-in-the-world.md)).

## 2. Versions and maturity

### 2.1 Spec versions

| Version | Status (as labelled by the project) | Notes |
|---|---|---|
| v0.8 | Legacy / "Prior" | `beginRendering`, `surfaceUpdate`, `dataModelUpdate`, `deleteSurface`; client event `userAction`. Designed for structured output. |
| v0.9 | Previous stable (a2ui.org) / "Prior, feature complete, legacy support" (roadmap) | "Prompt-first" redesign: `createSurface`, `updateComponents`, `updateDataModel`, client-side functions, custom catalogs. |
| **v0.9.1** | **Current production / "stable release"** | Minor refinements. Spec header: "Status: Current Production", created Nov 20 2025, last updated Dec 3 2025. |
| v1.0 | Release candidate ("previously known as 0.10") | Breaking changes (section 3.6). Renderer support "Planned" everywhere. |

Sources: [a2ui.org](https://a2ui.org), [v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md), [v0.9.1 README](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/README.md), [v1.0 README](https://github.com/a2ui-project/a2ui/blob/main/specification/v1_0/README.md), [roadmap](https://github.com/a2ui-project/a2ui/blob/main/docs/public/roadmap.md).

The roadmap targets **finalizing v1.0 in Q4 2026** with "stability guarantees" and a "migration path from v0.9" ([roadmap](https://github.com/a2ui-project/a2ui/blob/main/docs/public/roadmap.md)), i.e. inside the project window. **Build against v0.9.1 via the `v0_9` entry points and pin exact package versions.**

### 2.2 Package versions (npm / PyPI, checked 2026-10-20)

| Package | Version (date) | Note |
|---|---|---|
| npm `@a2ui/react` | 0.14.0 (2026-10-17) | depends on `zod ^3.25.76`, `@a2ui/web_core ^0.14.0`; peers `react`/`react-dom` 18 or 19 and `zod ^3.25.76` |
| npm `@a2ui/web_core` | 0.14.0 (2026-10-17) | shared core for all web renderers |
| npm `@a2ui/lit` | 0.14.0 | reference renderer |
| npm `@a2ui/angular` | 0.13.0 | |
| npm `@a2ui/agent` | 0.0.1 (2026-10-19) | TypeScript agent SDK, very new |
| PyPI `a2ui-agent-sdk` | 0.9.0 (2026-10-17) | Python agent SDK (section 7.2) |
| PyPI `a2ui-core` | 0.4.0 | |
| PyPI `a2ui-adk` | 0.1.0 (2026-10-19) | ADK integration |
| PyPI `a2ui-a2a` | 0.1.0 (2026-10-19) | A2A integration |

Sources: [npm registry](https://registry.npmjs.org/@a2ui/react), [PyPI a2ui-agent-sdk](https://pypi.org/project/a2ui-agent-sdk/), [GitHub releases](https://github.com/a2ui-project/a2ui/releases).

## 3. Message model (v0.9.1)

### 3.1 Server (agent) to client (renderer)

Every message is one JSON object with `"version": "v0.9.1"` and **exactly one** of four keys ([v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)):

| Message | Fields | Semantics |
|---|---|---|
| `createSurface` | `surfaceId` (req), `catalogId` (req), `theme` (opt), `sendDataModel` (opt, default false) | Creates a UI region. `surfaceId` and `catalogId` are fixed afterwards; re-creating an existing id without deleting it first is an error. |
| `updateComponents` | `surfaceId`, `components` (flat list) | Adds/updates components. Exactly one component must have `id: "root"`; anything sent before `root` exists is buffered. |
| `updateDataModel` | `surfaceId`, `path` (JSON Pointer, default `/`), `value` (omit to delete the key) | Upserts data without resending the component structure. |
| `deleteSurface` | `surfaceId` | Removes the surface. |

- **Streaming:** the spec's example stream is JSONL (one message per line).
- **Transport requirements:** reliable, in-order delivery (A2UI updates are stateful, so out-of-order delivery can corrupt UI state), per-message framing, and a metadata channel.
- **Version strings:** the React renderer's own examples use `version: 'v0.9'`; the `web_core` schemas accept both `'v0.9'` and `'v0.9.1'` ([web_core server-to-client.ts](https://github.com/a2ui-project/a2ui/blob/main/typescript/core/web_core/src/v0_9/schema/server-to-client.ts)).

### 3.2 Components, data binding, functions

All from the [v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md):

- **Adjacency list:** components are a flat list `{id, component: "<Type>", ...props}`. Containers reference children by id via `child`, or via `children` (an array of ids, or a template `{componentId, path}` that repeats over a list).
- **Data binding:** any bindable property takes a literal, `{"path": "/json/pointer"}` (RFC 6901), or a `FunctionCall` such as `{"call": "formatString", "args": {...}}`. Inside templates, relative paths resolve against the current list item.
- **Two-way binding:** input components (`TextField`, `CheckBox`, `Slider`, `ChoicePicker`, `DateTimeInput`) write to the local data model immediately; nothing goes over the network until an action fires.
- **Basic catalog components:** Text (simple Markdown), Image, Icon, Video, AudioPlayer, Row, Column, List, Card, Tabs, Divider, Modal, Button, CheckBox, TextField, DateTimeInput, ChoicePicker, Slider.
- **Basic catalog functions:** `required`, `regex`, `length`, `numeric`, `email`, `formatString`, `formatNumber`, `formatCurrency`, `formatDate`, `pluralize`, `openUrl`, `and`, `or`, `not`.
- **Validation:** `checks` on interactive components disable a Button while any check fails.
- **No map or chart in the basic catalog.** Para-Oracle needs custom components for both.

### 3.3 Example: "pick a launch site" surface (illustrative)

Spec format; `LaunchSiteMap` is a **custom** component the team would define, and the site data is a placeholder.

```jsonl
{"version":"v0.9.1","createSurface":{"surfaceId":"pick_site_1","catalogId":"https://para-oracle.example/catalogs/v1/catalog.json"}}
{"version":"v0.9.1","updateComponents":{"surfaceId":"pick_site_1","components":[
  {"id":"root","component":"Card","child":"col"},
  {"id":"col","component":"Column","children":["q","map"]},
  {"id":"q","component":"Text","text":"Where would you like to launch tomorrow? Click a site on the map.","variant":"h3"},
  {"id":"map","component":"LaunchSiteMap",
   "sites":{"path":"/sites"},
   "selectedSiteId":{"path":"/selection/siteId"},
   "onSelect":{"event":{"name":"site_selected","context":{"siteId":{"path":"/selection/siteId"}}}}}
]}}
{"version":"v0.9.1","updateDataModel":{"surfaceId":"pick_site_1","path":"/sites","value":[{"id":"site-123","name":"Example launch","lat":46.6,"lon":7.9}]}}
```

In real JSONL each message is one line; the second message is wrapped here for readability. When the user clicks a marker, the renderer sends back:

```json
{"version":"v0.9.1","action":{"name":"site_selected","surfaceId":"pick_site_1","sourceComponentId":"map","timestamp":"2026-10-20T09:15:00Z","context":{"siteId":"site-123"}}}
```

### 3.4 Client to server: actions, data model, errors, capabilities

- **Two kinds of action** ([actions concept](https://a2ui.org/concepts/actions/), [v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)):
  - `action.event` = `{name, context}` is sent to the agent; `name` is the stable identifier the agent switches on.
  - `action.functionCall` runs a local client function; the agent is **not** informed.
- **`action` message** fields (all required): `name`, `surfaceId`, `sourceComponentId`, `timestamp` (ISO 8601), `context`. Before sending, the renderer resolves every `{path}` in `context` against the local data model, so the agent gets the values as of click time. In v0.8 the top-level key was `userAction`.
- **`sendDataModel: true`** on `createSurface`: the client attaches the surface's **entire data model** to the metadata of every message it sends to the server that created the surface (actions and typed user queries), under `a2uiClientDataModel` (`{surfaces: {<surfaceId>: <data model>}}`). This enables "verbal shortcuts": the user types "ok submit" and the agent reads the current form values ([actions concept](https://a2ui.org/concepts/actions/)).
- **`error` message:** standard payload `{code: "VALIDATION_FAILED", surfaceId, path, message}`, meant to be fed back to the LLM so it can self-correct.
- **Capabilities:** the client sends `a2uiClientCapabilities` in transport metadata: `supportedCatalogIds` (required, ordered by preference) and optional `inlineCatalogs`. The agent picks one catalog per surface; if nothing matches it sends no UI ([catalogs concept](https://a2ui.org/concepts/catalogs/)). Servers advertise their own capabilities per transport (e.g. A2A AgentCard).
- **Agent-side handling:** switch on the action `name`; often the event becomes a hidden LLM query. The [agents reference](https://github.com/a2ui-project/a2ui/blob/main/docs/public/reference/agents.md) says user interactions "can be treated as new user input."

### 3.5 Vocabulary across versions

| Concept | v0.8 (legacy) | v0.9 / v0.9.1 (use this) | v1.0 candidate |
|---|---|---|---|
| Start a surface | `beginRendering` | `createSurface` | `createSurface` (may include initial `components` and `dataModel`; `catalogId` optional; `theme` removed) |
| Components | `surfaceUpdate` | `updateComponents` | `updateComponents` |
| Data | `dataModelUpdate` | `updateDataModel` | `updateDataModel` (`value` required; `null` deletes) |
| Remove | `deleteSurface` | `deleteSurface` | `deleteSurface` |
| User event | `userAction` | `action` | `action` (+ optional `userMessage`, `metadata`) |
| Bindings | | `{"path": ...}`, `{"call": ...}` | `{"@path": ...}`, `{"@call": ...}`, `@index` |
| Roles | client/server | client/server | renderer/agent (schema files renamed) |

Sources: [React README](https://github.com/a2ui-project/a2ui/blob/main/typescript/renderers/react/README.md), [actions concept](https://a2ui.org/concepts/actions/), [v1.0 evolution guide](https://github.com/a2ui-project/a2ui/blob/main/specification/v1_0/docs/evolution_guide.md).

### 3.6 What v1.0 adds

Per the [v1.0 evolution guide](https://github.com/a2ui-project/a2ui/blob/main/specification/v1_0/docs/evolution_guide.md):

- Bidirectional function RPC: `callRendererFunction` / `rendererFunctionResponse` (agent calls a renderer function) and `callAgentFunction` / `agentFunctionResponse` (renderer calls an agent function).
- Several catalogs in one surface, with a per-component `catalogId`.
- `allowedParents` / `allowedChildren` composition rules; `ValidationResult` objects from checks; an `instructions` field in catalogs.
- MIME type standardized as `application/a2ui+json`.

**Conflict:** the a2ui.org homepage summarizes v1.0 differently: client-to-server RPC via `actionResponse`, action IDs, and `theme` renamed to `surfaceProperties` (as of 2026-10-20). The evolution guide is the more detailed primary source; watch which wording wins if v1.0 is finalized during the project.

## 4. Catalogs and custom components

### 4.1 Catalog concept

- A **catalog** is a JSON Schema listing the components, functions and theme an agent may use; agent output is validated against it ([catalogs concept](https://a2ui.org/concepts/catalogs/)).
- `catalogId` is conventionally a URI but need not resolve; agent and client must both hold the definition in advance. Set the schema's `$id` and `catalogId` to the same URI ([v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)).
- **Validator rules for custom catalogs:** child references must use `common_types.json#/$defs/ComponentId`, child lists must use `ChildList`; a plain string is treated as static text and not checked ([v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)).
- **One catalog per surface in v0.9** (mixing arrives in v1.0). The Para-Oracle catalog must therefore **include the basic components it needs as well as the custom ones**. Catalogs can reuse basic definitions with `$ref` inside `allOf` ([catalogs concept](https://a2ui.org/concepts/catalogs/)). The Python SDK requires catalogs to be "freestanding" (no external refs except common types) ([agent_development.md](https://github.com/a2ui-project/a2ui/blob/main/python/a2ui_agent/agent_development.md)).

### 4.2 Reference examples in the A2UI repo

- **`rizzcharts`** (v0.9) adds `GoogleMap` (`center`, `zoom`, `pins`; display only, **no click action**), `Chart` (`doughnut`/`pie`, `chartData`) and `Canvas` (side panel) ([rizzcharts catalog](https://github.com/a2ui-project/a2ui/blob/main/samples/community/agent/adk/rizzcharts/catalog_schemas/0.9/rizzcharts_catalog_definition.json), [map example](https://github.com/a2ui-project/a2ui/blob/main/samples/community/agent/adk/rizzcharts/examples/rizzcharts_catalog/0.9/map.json)).
- **`custom-components-example`** inline catalog adds `OrgChart` (has an `action` property) and `WebFrame` ([inline catalog](https://github.com/a2ui-project/a2ui/blob/main/samples/agent/adk/custom-components-example/inline_catalog_0.9.json)).
- The v0.8 Lit **`org-chart.ts`** merges the clicked node's data into the action context before dispatching: a precedent for "click something, send data back" ([org-chart.ts](https://github.com/a2ui-project/a2ui/blob/main/samples/community/custom-lit-components/org-chart.ts)).

### 4.3 Registering a custom component in React (v0.9)

Documented API ([React README](https://github.com/a2ui-project/a2ui/blob/main/typescript/renderers/react/README.md)):

- **Component API:** `{name, schema: z.object({...})}` using `CommonSchemas` from `@a2ui/web_core/v0_9` (`DynamicString`, `DynamicBoolean`, `Action`, `Checkable.shape.checks`). Other exported schemas: `DynamicNumberSchema`, `DynamicValueSchema` (literal, array, binding or call), `ChildListSchema`, `ActionSchema` ([web_core common-types.ts](https://github.com/a2ui-project/a2ui/blob/main/typescript/core/web_core/src/v0_9/schema/common-types.ts)).
- **Implementation:** `createComponentImplementation(Api, ({props, buildChild}) => <JSX/>)` from `@a2ui/react/v0_9`. Its "Generic Binder":
  - delivers dynamic props as plain values;
  - injects a setter per dynamic prop (for `username` it adds `props.setUsername(v)`), which writes to the bound path;
  - turns `Action` props into ready-to-call `() => void` functions that resolve their context and notify the server;
  - adds `props.isValid` and `props.validationErrors` when the schema has `checks`.
- **Escape hatch:** `createBinderlessComponentImplementation` gives raw `ComponentContext` access.
- **Catalog and processor:** `new Catalog(catalogIdUrl, 'v0.9', [componentImpls], [functionImpls])` from `@a2ui/web_core/v0_9`, passed to `new MessageProcessor([catalog], actionHandler)`. The **second constructor argument is the action handler**; the official React shell uses it to forward `{version: 'v0.9', action}` to its agent ([React shell App.tsx](https://github.com/a2ui-project/a2ui/blob/main/samples/client/react/shell/src/App.tsx)). Render each surface with `<A2uiSurface surface={surface} />` and keep React state in sync via `processor.onSurfaceCreated` / `onSurfaceDeleted`.
- **Reusing basic components:** `@a2ui/web_core/v0_9/basic_catalog` exports the individual basic components (`A2uiText`, `A2uiButton`, `A2uiColumn`, ...) and `BASIC_FUNCTIONS`. The built-in basic catalog id is `https://a2ui.org/specification/v0_9/catalogs/basic/catalog.json` ([basic_catalog/catalog.ts](https://github.com/a2ui-project/a2ui/blob/main/typescript/core/web_core/src/v0_9/basic_catalog/catalog.ts)); see gotcha 3 in section 9.
- **Universal components:** a Lit-based `A2uiLitElement` web component works in Lit, React and Angular, and the React renderer can mix it with React components ([universal components guide](https://a2ui.org/guides/authoring-universal-components/)).

**Sketch (not run; based on the APIs above):** the `LaunchSiteMap` custom component.

```tsx
import {z} from 'zod'; // must be zod 3.x (see section 9, gotcha 6)
import {Catalog, CommonSchemas, DynamicValueSchema, MessageProcessor} from '@a2ui/web_core/v0_9';
import {A2uiText, A2uiColumn, A2uiCard, A2uiButton, BASIC_FUNCTIONS} from '@a2ui/web_core/v0_9/basic_catalog';
import {createComponentImplementation} from '@a2ui/react/v0_9';

export const LaunchSiteMapApi = {
  name: 'LaunchSiteMap',
  schema: z.object({
    sites: DynamicValueSchema,                    // literal array or {path}; verify what the binder hands you
    selectedSiteId: CommonSchemas.DynamicString,  // binder injects props.setSelectedSiteId()
    onSelect: CommonSchemas.Action,               // binder turns this into () => void
  }),
};

export const LaunchSiteMap = createComponentImplementation(LaunchSiteMapApi, ({props}) => (
  <SwissMap /* MapLibre GL + swisstopo style, our own component */
    sites={props.sites as Site[]}
    selectedId={props.selectedSiteId}
    onMarkerClick={(id) => { props.setSelectedSiteId?.(id); props.onSelect?.(); }}
  />
));

export const paraCatalog = new Catalog(
  'https://para-oracle.example/catalogs/v1/catalog.json', 'v0.9',
  [A2uiText, A2uiColumn, A2uiCard, A2uiButton, LaunchSiteMap /*, ForecastTimeline */],
  BASIC_FUNCTIONS,
);
const processor = new MessageProcessor([paraCatalog], (action) => postToBackend({version: 'v0.9', action}));
```

Why it should work: input writes are synchronous and action context paths are resolved at dispatch time, so `siteId` arrives in `context` ([actions concept](https://a2ui.org/concepts/actions/)). **(unverified)** that the binder injects `setSelectedSiteId` for a custom component's `DynamicString` prop exactly as it does `setUsername` in the README, and that `DynamicValueSchema` resolves an array-valued prop to a plain array. **(unverified)** that React implementations and the web-component basic components can be mixed in one `Catalog` array as above (the universal guide suggests yes).

The agent side needs a matching JSON Schema entry, shaped like rizzcharts' `GoogleMap`: `allOf` of `ComponentCommon`, `CatalogComponentCommon` and the component's own properties, plus `unevaluatedProperties: false`.

### 4.4 Map tiles for Switzerland

- **swisstopo vector style for MapLibre:** `https://vectortiles.geo.admin.ch/styles/ch.swisstopo.lightbasemap.vt/style.json` (Light Base Map; attribution "© swisstopo") ([geo.admin vector tiles](https://docs.geo.admin.ch/visualize-data/vector-tiles.html)).
- **Raster WMTS in EPSG:3857** (Leaflet or MapLibre): `https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-farbe/default/{Time}/3857/{TileMatrix}/{TileCol}/{TileRow}.jpeg` from the [WMTS capabilities](https://wmts.geo.admin.ch/EPSG/3857/1.0.0/WMTSCapabilities.xml); `current` works as `{Time}`. Both URLs returned HTTP 200 on 2026-10-20 ([geo.admin WMTS docs](https://docs.geo.admin.ch/visualize-data/wmts.html)).
- **Terms:** the docs only link the [FSDI general terms of use](https://www.geo.admin.ch/en/general-terms-of-use-fsdi); check them (including any fair-use limits) before a public demo. Further map layers (glider chart, obstacles, wildlife zones) are covered in [data-sources.md](data-sources.md).
- **Map library versions** (npm, 2026-10-20): `maplibre-gl` 6.15.0, `leaflet` 1.9.4, `react-leaflet` 5.0.0.

## 5. Renderers

| Renderer | Package / location | v0.9.1 | v1.0 | Notes |
|---|---|---|---|---|
| React | `@a2ui/react` + `@a2ui/web_core` | Stable | Planned | Official React renderer launched in the Q2 2026 milestone (roadmap); visual-parity tests against Lit (React README) |
| Lit (web components) | `@a2ui/lit` | Stable | Planned | Reference implementation; `<a2ui-surface>` |
| Angular | `@a2ui/angular` | Stable | Planned | `provideA2Ui({catalogs, actionHandler})` |
| Flutter (GenUI SDK) | `flutter/genui` | Stable | Planned | Mobile, desktop, web |
| Jetpack Compose | AndroidX `a2ui` | Alpha | Planned | |
| SwiftUI | none yet | – | Planned | |
| Community | json-render (Vercel; React, Zod), Lynx (v0.9), AGenUI (v0.9), a2ui-react-native (v0.8), A2UI-Android (v0.8) | varies | | json-render docs still show v0.8-style message names |

Sources: [renderers reference](https://a2ui.org/reference/renderers/) (as of 2026-10-20), [client setup](https://a2ui.org/guides/client-setup/), [roadmap](https://github.com/a2ui-project/a2ui/blob/main/docs/public/roadmap.md), [React README](https://github.com/a2ui-project/a2ui/blob/main/typescript/renderers/react/README.md), [json-render A2UI](https://json-render.dev/docs/a2ui). Install: `npm install @a2ui/react @a2ui/web_core` ([client setup](https://a2ui.org/guides/client-setup/)).

## 6. Transports

- **Spec bindings:** A2A (each envelope is one A2A message Part; capabilities and data model travel in metadata; a session maps to `contextId`) and AG-UI. MCP, SSE + JSON-RPC, WebSockets and REST are listed as possible carriers ([v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)).
- **Conflict on the status of simpler transports:** the [transports concept](https://a2ui.org/concepts/transports/) page lists A2A and AG-UI as Stable, REST as Planned, WebSockets and SSE as Proposed (its custom-transport examples are still "TODO"); the [roadmap](https://github.com/a2ui-project/a2ui/blob/main/docs/public/roadmap.md) marks REST, WebSockets and MCP as "Complete".
- **Practical conclusion:** the renderer only needs `processor.processMessages(msgs)`, so any ordered JSON stream works, including our own **FastAPI SSE** endpoint. The official React shell talks A2A through a Vite proxy (`/a2a` → `localhost:10002`) ([React shell README](https://github.com/a2ui-project/a2ui/blob/main/samples/client/react/shell/README.md)).
- **A2UI over MCP** ([guide](https://a2ui.org/guides/a2ui_over_mcp/)): static templates (`createSurface` + `updateComponents`) are MCP resources (`a2ui://...`, MIME `application/a2ui+json`); tools return only `updateDataModel`; user actions come back as an `a2ui_action` tool call carrying all five action fields. This "template + data" split fits Para-Oracle well.

## 7. Driving A2UI from an LLM

### 7.1 Prompt-first generation and validation

- v0.9 is deliberately **"prompt-first"**: schema and examples go into the prompt instead of a structured-output schema, at the cost of "more complex post-generation validation" ([v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)).
- Recommended loop: **prompt → generate → validate**, sending `VALIDATION_FAILED` errors back to the LLM for self-correction.

### 7.2 Python agent SDK (`pip install a2ui-agent-sdk`, framework-agnostic)

Sources: [SDK README](https://github.com/a2ui-project/a2ui/blob/main/python/a2ui_agent/README.md), [agent_development.md](https://github.com/a2ui-project/a2ui/blob/main/python/a2ui_agent/agent_development.md).

- **`A2uiGenerator`** holds the catalogs: `CatalogConfig(BasicCatalog(ProtocolVersion.V0_9))` or `CatalogConfig.from_path("catalog.json")`. `generator.create_processor(client_capabilities)` returns an **`A2uiRequestProcessor`**.
- **`processor.prompt_snippet`**: catalog and format text for the system prompt. Few-shot examples via `load_examples(..., validate=True)`.
- **Token pruning:** `ComponentPruningTransformer([...])` and `schema_to_prompt(..., allowed_messages=[...])`.
- **Parsing:** `processor.parse_response(full_text)` parses, heals simple JSON errors (e.g. trailing commas) and validates, raising `A2uiValidationError`. For streaming, `processor.create_parser()` then `parser.parse_chunk(chunk)` yields valid UI messages before the JSON block is complete.
- **Output delimiters:** the LLM wraps UI JSON in `<a2ui-json>...</a2ui-json>` (`BlockLexer`, `A2UI_OPEN_TAG` / `A2UI_CLOSE_TAG`); text outside the tags becomes `TextPart`s.
- **Inference formats:** direct JSON (default; the one that streams); **Express**, a compact DSL defined by an ANTLR grammar and compiled to A2UI JSON; Elemental and Atom (experimental).
- **`validate_payload(catalogs, payload)`** validates like a renderer would; use it on server-built templates too ([A2UI over MCP guide](https://a2ui.org/guides/a2ui_over_mcp/)).
- The core package must not import any agent framework or model SDK, so it combines directly with the Anthropic SDK.

### 7.3 Claude-specific constraints

- **Current models** ([models overview](https://platform.claude.com/docs/en/about-claude/models/overview); prices as of 2026-10-20, check current docs):

  | Model | API id | Price per MTok (input / output) | Context |
  |---|---|---|---|
  | Claude Opus 5.5 | `claude-opus-5-5` | $4 / $20 | 1M |
  | Claude Sonnet 5.5 | `claude-sonnet-5-5` | $2 / $10 | 1M |
  | Claude Haiku 5.5 | `claude-haiku-5-5` | from $0.10 / $0.50 | 1M |

  The docs suggest starting with Opus 5.5 for most workloads; Claude Fable 5.1 (`claude-fable-5-1`, $10 / $50) targets demanding long-horizon reasoning and is not needed here.
- **Strict tool use / structured outputs** ([structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), as of 2026-10-20, check current docs): `strict: true` on a tool (or `output_config.format`) guarantees schema-conformant input, but only for a JSON Schema subset:
  - **not supported:** recursive schemas, external `$ref`, `allOf` with `$ref`, numeric constraints (`minimum`, `maximum`, `multipleOf`), string length constraints, complex types inside `enum`;
  - `additionalProperties` must be `false` on objects;
  - per request at most **20 strict tools**, **24 optional parameters** and **16 union-typed parameters**; very complex schemas can still fail to compile.

  **Implication:** the full A2UI catalog schema (`allOf` + `$ref`, `oneOf`, `unevaluatedProperties`, min/max) **cannot be used directly as a strict tool schema**. Either (a) generate A2UI prompt-first and validate with the A2UI SDK, or (b) expose **small, domain-specific strict UI tools** (e.g. `ask_user_pick_site(question, site_ids)`) and build A2UI on the server, CopilotKit's "fixed schema" idea ([CopilotKit fixed schema](https://docs.copilotkit.ai/generative-ui/a2ui/fixed-schema)).
- **Forced tool choice:** on Opus 5.5, Sonnet 5.5 (and Fable 5.1), `tool_choice` `any` / `tool` returns a 400 error; `auto` and `none` still work ([define tools: forcing tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools#forcing-tool-use); check current docs). Haiku 5.5 does accept forced tool use. Use `auto`, steer via the system prompt, and add `strict: true`, as the docs recommend.
- **Streaming tool inputs:** `eager_input_streaming: true` on a tool (with streaming on) streams large tool inputs as they are generated, without server-side buffering or validation, so the accumulated input may be partial or invalid JSON and must be validated by us ([fine-grained tool streaming](https://platform.claude.com/docs/en/agents-and-tools/tool-use/fine-grained-tool-streaming)).

### 7.4 Frameworks and LLM integrations

- **Google ADK:** the Python agent samples (`samples/agent/adk/...`) use ADK. The restaurant finder defaults to `gemini-3.6-flash` and needs `GEMINI_API_KEY` ([restaurant_finder agent](https://github.com/a2ui-project/a2ui/blob/main/samples/agent/adk/restaurant_finder/agent.py)). A Node port (`samples/agent/node/restaurant_finder`) calls Gemini directly via `@google/genai` and builds A2UI with the new `@a2ui/agent` SDK, without ADK ([Node sample README](https://github.com/a2ui-project/a2ui/blob/main/samples/agent/node/restaurant_finder/README.md)). ADK can use Claude via the `LiteLlm` connector with an Anthropic API key, or the native `Claude` wrapper on Google's Agent Platform ([ADK Anthropic models](https://adk.dev/agents/models/anthropic/)). `a2ui-adk` provides `SendA2uiToClientToolset` and `A2uiEventConverter` ([authoring components](https://a2ui.org/guides/authoring-components/)). Roadmap: ADK integration "In Progress".
- **CopilotKit / AG-UI:** the main documented route for "any agent framework" ([A2UI with any agent framework](https://a2ui.org/guides/a2ui-with-any-agent-framework/), [CopilotKit A2UI](https://docs.copilotkit.ai/generative-ui/a2ui)):
  - `createCatalog(definitions, renderers, {catalogId, includeBasicCatalog: true})` registers React renderers with Zod props.
  - **Dynamic schema** mode: passing a catalog to `<CopilotKit a2ui={{catalog}}>` injects a `generate_a2ui` tool, which runs a secondary LLM (subagent) that generates the UI ([dynamic schema](https://docs.copilotkit.ai/generative-ui/a2ui/dynamic-schema)). Minimum version CopilotKit 1.61.2 **(unverified)**.
  - **Fixed schema** mode: the agent's tool returns `{"a2ui_operations": [...]}` (`createSurface` + `updateComponents` + `updateDataModel`) and the LLM supplies only data; described as the fastest approach (no secondary LLM call) with no LLM schema drift ([fixed schema](https://docs.copilotkit.ai/generative-ui/a2ui/fixed-schema)).
  - Versions (npm, 2026-10-20): CopilotKit 1.79.1, `@ag-ui/core` 1.0.3.
- **AG2** has a native `A2UIAgent` (roadmap: "Complete").
- **Claude Agent SDK, OpenAI Agents SDK, LangGraph, CrewAI:** no official A2UI integration; roadmap status "Proposed" ([roadmap](https://github.com/a2ui-project/a2ui/blob/main/docs/public/roadmap.md)). With Claude, either write the loop with the Anthropic SDK plus the A2UI Python SDK, or go through AG-UI/CopilotKit.

## 8. Official samples and quick starts

- **Lit restaurant finder:** `git clone https://github.com/a2ui-project/a2ui.git`, set `GEMINI_API_KEY`, then `corepack enable && yarn install && cd samples/client/lit && yarn demo:restaurant`; opens at `http://localhost:5173` ([repo README](https://github.com/a2ui-project/a2ui)).
- **React shell** ([React shell README](https://github.com/a2ui-project/a2ui/blob/main/samples/client/react/shell/README.md)):
  1. `yarn install && yarn build:all` at the repo root.
  2. Agent: `samples/agent/adk/restaurant_finder` with `uv run .` (port 10002).
  3. `samples/client/react/shell` with `yarn dev`, then open `http://localhost:5003`.
- **Custom components:** `samples/community/agent/adk/rizzcharts` (Chart, GoogleMap, Canvas); `samples/agent/adk/custom-components-example` (OrgChart, WebFrame, inline catalog); `samples/community/custom-lit-components` ([repo tree](https://github.com/a2ui-project/a2ui/tree/main/samples)).
- **A2UI over MCP:** `samples/community/mcp/a2ui-over-mcp-recipe` ([guide](https://a2ui.org/guides/a2ui_over_mcp/)).
- **Tools:** A2UI Composer (visual JSON editor, a2ui-project.github.io/composer); A2UI Theater (streams scenarios across Lit, React and Angular); `npx create-ag-ui-app@latest` ([repo README](https://github.com/a2ui-project/a2ui), [a2ui.org](https://a2ui.org)).

## 9. Gotchas

1. **Mixed doc versions.** Some pages still show v0.8 shapes: the A2UI-over-MCP Button example uses nested `"component": {"Button": {...}}` and raw-string context paths ([guide](https://a2ui.org/guides/a2ui_over_mcp/)); json-render's A2UI page uses `surfaceUpdate` / `beginRendering` ([json-render A2UI](https://json-render.dev/docs/a2ui)). Always check against the **v0.9.1 spec**.
2. **Incomplete docs.** Custom-transport examples, parts of the agent development guide and React-specific custom-catalog docs ("coming soon") are missing ([transports](https://a2ui.org/concepts/transports/), [agent development](https://a2ui.org/guides/agent-development/), [defining your own catalog](https://a2ui.org/guides/defining-your-own-catalog/)). The React README and source code are the most reliable references.
3. **Basic catalog id mismatch.** `web_core` code uses `.../v0_9/catalogs/basic/catalog.json`; the v0.9.1 spec examples use `.../v0_9_1/...`. Agent and client must use the same string ([basic_catalog/catalog.ts](https://github.com/a2ui-project/a2ui/blob/main/typescript/core/web_core/src/v0_9/basic_catalog/catalog.ts), [v0.9.1 spec](https://github.com/a2ui-project/a2ui/blob/main/specification/v0_9_1/docs/a2ui_protocol.md)). Not an issue while all surfaces use our own catalog.
4. **Sample data quirks.** rizzcharts `map.json` uses dotted flat keys (`"mapConfig.center.lat"`) in `updateDataModel` that do not match its JSON Pointer bindings (`/mapConfig.center`). Do not copy blindly ([map example](https://github.com/a2ui-project/a2ui/blob/main/samples/community/agent/adk/rizzcharts/examples/rizzcharts_catalog/0.9/map.json)).
5. **Agent output is untrusted.** Phishing (spoofed UIs), XSS via property values and DoS via layout complexity are possible. Sanitize text, use a CSP, and do not expose iframe/webview components (e.g. `WebFrame`) unless necessary ([React README, Security](https://github.com/a2ui-project/a2ui/blob/main/typescript/renderers/react/README.md)).
6. **Zod major version.** `@a2ui/react` 0.14.0 depends on, and lists as a peer dependency, `zod ^3.25.76`, while `npm install zod` currently gives 4.x (4.6.7 on 2026-10-20). Install `zod@3` explicitly so custom component schemas use the same Zod as the renderer (npm registry metadata; the effect of a 4.x mix is **(unverified)**).

---

## 10. Alternatives

| Option | What it is | Status (Oct 2026) | Interactive map with click-back answer | Works with Claude | Fit for Para-Oracle |
|---|---|---|---|---|---|
| **A2UI** | Declarative UI JSON + native renderers + catalog | Spec v0.9.1 current, v1.0 RC; README "early stage public preview" | Yes, custom component + `Action` | Yes (model-agnostic Python SDK; or ADK + LiteLlm) | Good if scoped (section 11). Matches the team's choice. |
| **AG-UI** | Event/transport protocol agent ↔ UI (event categories include Lifecycle, Text Message, Tool Call, State, Activity, Subagent, Reasoning, Draft and Special/Custom) | `@ag-ui/core` 1.0.3; many integrations; Claude Agent SDK community-supported | Not a UI spec; carries A2UI or tool calls | Yes | Optional pipe; not needed with our own SSE endpoint. |
| **CopilotKit** | React + Node runtime on AG-UI. `useComponent` (tool-based UI), `useHumanInTheLoop` (`render` gets a `respond` callback), built-in A2UI | v1.79.1 | Yes: `useHumanInTheLoop` renders the map, `respond(result)` returns the pick as tool result | BuiltInAgent uses the Vercel AI SDK, so Anthropic models work; model strings use `provider:model` (e.g. `anthropic:claude-sonnet-4-6`), and the docs say `/` also works | Fastest path to a polished chat, but adds a Node runtime next to the Python data code. Built-in Agent does not support HITL interrupts. |
| **MCP Apps** (+ MCP-UI) | MCP extension (SEP-1865): tools link to `ui://` HTML resources rendered in sandboxed iframes; JSON-RPC over postMessage. MCP-UI now provides the client SDK (`@mcp-ui/client`, AppRenderer) | Spec 2026-01-26 Stable; hosts include Claude, Claude Desktop, ChatGPT, VS Code Copilot, M365 Copilot, Goose | Yes (even a CesiumJS map-server example); the iframe can call tools | Yes, runs inside Claude itself | Good if shipped as an MCP server inside Claude/ChatGPT; heavier for our own chat (needs AppBridge or `@mcp-ui/client`). |
| **OpenAI Apps SDK** | ChatGPT layer on MCP Apps (`window.openai` for ChatGPT-only extras) | OpenAI recommends MCP Apps standard keys and the `ui/*` bridge for new apps | Yes, inside ChatGPT | Not relevant (ChatGPT host) | Poor fit for a standalone app. |
| **OpenAI ChatKit** | Embeddable chat UI with widgets | Beta (`OpenAI-Beta: chatkit_beta=v1`); Agent Builder hosted path shuts down 2026-11-30 | Limited to its widget set; custom map unclear | Self-hosted (advanced) path: the Python SDK can "connect to any agentic service" | Not recommended (OpenAI-centric, shifting). |
| **Vercel AI SDK** (`ai` 7.x) | TS toolkit; tool calls become typed `tool-<name>` message parts rendered in React; client tools without `execute` are answered via `addToolOutput` + `sendAutomaticallyWhen: lastAssistantMessageIsCompleteWithToolCalls` | `ai` 7.0.146, `@ai-sdk/anthropic` 4.0.84; docs still mention "AI SDK 5.0" naming | Yes: HITL client tool renders the map; the click calls `addToolOutput({tool, toolCallId, output})` | Yes (Anthropic provider) | Very good fit if the agent is TypeScript; Python data code would sit behind HTTP or MCP. |
| **DIY** | LLM calls typed UI tools; backend streams a typed widget spec; React renders Leaflet/MapLibre + swisstopo + charts | Fully under our control | Yes (pending `tool_use` answered by the click) | Yes (Anthropic SDK, strict tools) | Lowest risk; no standard UI protocol, so less "generative" layout. |

Sources: A2UI [ecosystem comparison](https://a2ui.org/introduction/agent-ui-ecosystem/); AG-UI [introduction](https://docs.ag-ui.com/introduction), [events](https://docs.ag-ui.com/concepts/events); CopilotKit [human in the loop](https://docs.copilotkit.ai/human-in-the-loop), [tool-based generative UI](https://docs.copilotkit.ai/generative-ui/tool-based), [model selection](https://docs.copilotkit.ai/built-in-agent/model-selection); MCP Apps / MCP-UI [docs](https://modelcontextprotocol.io/docs/extensions/apps), [ext-apps repo](https://github.com/modelcontextprotocol/ext-apps), [mcpui.dev](https://mcpui.dev/); OpenAI [MCP Apps in ChatGPT](https://developers.openai.com/apps-sdk/mcp-apps-in-chatgpt), [ChatKit](https://developers.openai.com/api/docs/guides/chatkit); Vercel [generative user interfaces](https://ai-sdk.dev/docs/ai-sdk-ui/generative-user-interfaces), [chatbot tool usage](https://ai-sdk.dev/docs/ai-sdk-ui/chatbot-tool-usage); npm registry for versions.

---

## 11. Recommendation (proposal, pending team agreement)

### 11.1 Proposed decision

Use **A2UI v0.9.1 as the UI wire format with the React renderer**, scoped as follows:

1. **Server-side templates for rich widgets.** The LLM never writes map or chart JSON. It calls small **strict** UI tools; the backend builds A2UI messages deterministically and checks each with `validate_payload` from `a2ui-agent-sdk`. This sidesteps the strict-schema limits (section 7.3) and LLM schema drift.
2. **Stretch goal: free-form layouts.** Claude emits prompt-first A2UI (basic components only, in `<a2ui-json>` tags) using `processor.prompt_snippet` and `parse_response`, with a `VALIDATION_FAILED` retry loop. Comparing template vs free-form reliability is a natural hypothesis-driven prompt-engineering experiment for the paper (hypothesis template: slides p. 78).
3. **Go/no-go gate (proposed Fri 06.11.2026).** If the React renderer plus custom map is not working by then, switch the front end to rendering the same typed widget specs directly (DIY). Map/chart React components, tools and backend carry over unchanged.

### 11.2 Minimal architecture

```
Browser (React + Vite + TS)
  Chat transcript (streamed text)
  A2UI surfaces inline in assistant messages: <A2uiSurface/> from @a2ui/react/v0_9
  Para-Oracle catalog = basic comps (Text, Column, Card, Button, ChoicePicker, ...) +
     LaunchSiteMap (MapLibre GL + swisstopo style; click -> setSelectedSiteId + onSelect)
     ForecastTimeline (wind speed/direction, gusts, rain, thunderstorm risk over time; any chart lib)
     SiteCard / AirspaceBriefing (optional)
  MessageProcessor([paraCatalog], action => POST /api/chat {type:"a2ui_action", action})
        |  POST /api/chat  {session_id, text | a2ui_action, a2uiClientCapabilities}
        v  SSE stream: event:text (deltas) | event:a2ui (one A2UI message per event) | event:done
Python FastAPI backend
  Agent loop: Anthropic Python SDK, Messages API with tools (strict), streaming
     model: claude-opus-5-5 (docs' default suggestion) or claude-sonnet-5-5 (cheaper/faster); tool_choice auto
  Data tools (wrap the existing repo outputs + a weather source; names as in data-pipeline.md §7.2):
     search_sites(region|bbox, wind_dir?) / get_site(site_id)
     get_landing_sites(site_id) / get_airspace(site_id|route)
     get_forecast(lat, lon, date)   # provider: team decision pending, see data-sources.md
  UI tools (strict, tiny schemas) -> A2UI template builders -> validate_payload
     ask_user_pick_site(question, site_ids[])          -> LaunchSiteMap surface
     ask_user_pick_point(question, center?, zoom?)     -> same map in free-point mode
     show_forecast_timeline(site_id, date)             -> ForecastTimeline surface
     show_site_cards(site_ids[])                       -> basic Card/List surface
  Session store (in memory is fine): messages, pending UI tool_use_id per surface, surface ids
```

- Data tools read `output/sites.json` (launch/landing sites) and `output/airspace/` (briefings) produced by `extract_launch_site_data.py` and `airspace_briefing.py`; schemas, deduplication and known data-quality issues are in [data-pipeline.md](data-pipeline.md). Forecast options (Open-Meteo is the recommended MVP source there) are in [data-sources.md](data-sources.md).
- Any airspace UI must carry the disclaimer the script already emits: not an official briefing; only AIP, DABS and NOTAM are binding (`airspace_briefing.py` lines 20, 570–572).

### 11.3 End-to-end flow: "click on the map to answer"

1. **User:** "I want to fly tomorrow near Interlaken, where should I start?" Browser POSTs `/api/chat` with the text.
2. **Claude calls data tools:** `search_sites(region="Interlaken")` on the repo data.
3. **Claude calls `ask_user_pick_site(question, site_ids)`.** The backend:
   - builds the `createSurface` / `updateComponents` / `updateDataModel` triple from section 3.3 with real sites filled in;
   - validates it and streams it as SSE `a2ui` events;
   - records `pending[surfaceId] = tool_use_id`;
   - **ends the HTTP turn without calling the LLM again** (the tool is "waiting for the user").
4. **Browser:** `processor.processMessages(msgs)` renders the map in the chat bubble.
5. **User clicks a marker.** The component calls `props.setSelectedSiteId(id)` then `props.onSelect()`. The renderer resolves `context.siteId` from `/selection/siteId` and calls the action handler with `{name: "site_selected", surfaceId, sourceComponentId: "map", timestamp, context: {siteId}}`; the browser POSTs `{type: "a2ui_action", action}`.
6. **Backend** looks up `pending[surfaceId]`, appends a **`tool_result`** for that `tool_use_id` (e.g. `{"selected_site_id": "...", "name": "..."}`) and resumes the Claude loop. Optionally it streams `updateDataModel` to highlight/lock the chosen site, or `deleteSurface`.
   - Answering the pending tool call with the click is the same idea as CopilotKit's `respond` and the AI SDK's `addToolOutput`.
   - It keeps the Claude history valid: every `tool_use` gets a matching `tool_result` before the next turn.
   - **If the user types instead of clicking**, send `tool_result` `{"status": "dismissed", "user_typed": true}` together with their text.
   - The A2UI docs' alternative (treat the action as a new hidden user message) also works, but the open `tool_use` must still be closed.
7. **Claude continues:** `get_forecast(site)`, `get_airspace(site)`, then `show_forecast_timeline(...)`. A new surface with the wind/rain timeline appears alongside streamed text advice.

**Fallback without a custom component:** render the same question with basic-catalog `ChoicePicker` + `Button`, with the action context bound to the picker's value. Works in any A2UI renderer.

### 11.4 Course requirements that affect the build

- **`requirements.txt` with all packages and versions** is an explicit prototype criterion (slides p. 32). The repo currently uses `pyproject.toml` + `uv.lock`; generate a pinned file from the lock (e.g. `uv export --format requirements.txt --no-hashes -o requirements.txt`) and commit it. Pin at least `a2ui-agent-sdk==0.9.0`, `anthropic`, `fastapi`, `uvicorn` (current PyPI 2026-10-20: `anthropic` 1.15.0, `fastapi` 0.151.0, `uvicorn` 0.54.0; check current docs).
- **JS front end:** install with exact versions (`npm install -E ...`) and **commit the lockfile** (`package-lock.json`, or `yarn.lock` / `pnpm-lock.yaml`) so the prototype is reproducible. Pin `@a2ui/react` and `@a2ui/web_core` at 0.14.0, `zod@3`, and the chosen map library.
- Other prototype criteria on slides p. 32: clearly demonstrated prompt-engineering techniques, documented code, intuitive UI with user feedback mechanisms. For A2UI surfaces this means (inference): loading and error states, a way to correct a wrong map pick (e.g. a "change site" `Button` or re-opening the surface), and thumbs up/down on answers. HCP step 6 asks for a deployed "GPT-powered app/prototype" (slides p. 29); confirm a Claude-based prototype is acceptable (inference: wording is likely generic).

### 11.5 Suggested work split (5 people; owners to be agreed)

| Role | Area |
|---|---|
| 1 | Chat shell, A2UI integration, SSE client |
| 2 | `LaunchSiteMap` (MapLibre/Leaflet + swisstopo) |
| 3 | `ForecastTimeline` and other charts |
| 4 | Backend agent loop, system prompt, UI tool templates |
| 5 | Data tools on repo data + weather source + small eval set of scenario prompts |

### 11.6 Milestones on the course calendar

Course dates from slides p. 24–25 (all Fridays 2026, 14:00–18:00); see [course-overview.md](../course/course-overview.md). Build milestones are proposals.

| Date | Course event | Proposed UI/agent milestone |
|---|---|---|
| now → Fri 30.10 | LS3: 2-min Campus Pitch; challenge task 3 Prompt Engineering | Spike: render a **hard-coded** A2UI JSONL file with the custom map in React; FastAPI SSE echo running. A screenshot of the map-in-chat can support the pitch. |
| Fri 06.11 | (no session) | Claude loop with one data tool and one UI tool end to end. **Go/no-go on A2UI.** |
| Fri 13.11 | LC4 Coaching; task 5 Iteration & Refinement (task 4 Prompt Evaluation runs in Learning Cycle 3 before it) | Show a first working prototype plus the evaluation plan (scenario set, gold standard) for feedback. |
| ~Fri 20.11 | LC5: Prompt Engineering, Security, Legal, Bias & "Final Presentation"; task 6 Prototype deployment sits in Learning Cycle 4 (13.11–20.11) | Deployed prototype by about 20.11 **(inference)**: forecast timeline, airspace, site cards, error handling; `requirements.txt` and lockfile committed. |
| 20.11 → Fri 11.12 | Final Presentation 11.12 (overview p. 24 says "20.11 /11.12": confirm) | User testing (≥6–8 users, HCP step 4), prompt iteration, stretch goal (LLM-composed layouts), polish, demo script. |
| 11.12 → Wed 13.01.2027 EOD | Paper + individual handbook chapters | Freeze versions; write up template-vs-free-form results. |

If the final presentation turns out to be on 20.11, the "deployed prototype" row is also the demo deadline; the early gate protects that.

### 11.7 Risks and mitigations

- **Spec and package churn** (v1.0 planned for Q4 2026): pin exact versions of `@a2ui/react`, `@a2ui/web_core` and `a2ui-agent-sdk`; stay on the `v0_9` entry points.
- **Thin React custom-component docs:** work from the React README, `samples/client/react/shell` and the universal-components guide; time-box with the 06.11 gate.
- **LLM reliability:** strict tools, server-built templates, `validate_payload`, and a small evaluation set of scenario conversations.
- **Safety-critical data on the map:** wind-direction filters must use normalized sectors (German O/NO/SO = E/NE/SE, French/Italian O/NO/SO = W/NW/SW; see [data-pipeline.md](data-pipeline.md)); keep the "not an official briefing" disclaimer on airspace output.
- **API cost** (check current docs): prompt caching for the large stable system prompt; consider `claude-sonnet-5-5` during development.
- **Privacy:** user locations and trip plans go to the model API; cover this in the security/legal part (LC5 topic, slides p. 25).

## 12. Open questions

- Does the React Generic Binder inject `setSelectedSiteId` for a custom component's `DynamicString` prop exactly as for `username`? Does `DynamicValueSchema` resolve array props (`sites`) to plain arrays? Verify in the week-1 spike.
- Can React implementations and the web-component basic components (`A2uiText`, `A2uiColumn`, ...) be mixed in one `web_core` `Catalog` array? The universal-components guide suggests yes; confirm in code.
- Which basic catalog id (`.../v0_9/...` vs `.../v0_9_1/...`) if the agent ever emits basic-catalog-only surfaces?
- v1.0 wording conflict (a2ui.org vs evolution guide, section 3.6): watch which wins if v1.0 is finalized during the project.
- Weather source (wind by altitude, rain, thunderstorm risk), its license and rate limits: see [data-sources.md](data-sources.md); team decision pending.
- Default model (`claude-opus-5-5` vs `claude-sonnet-5-5`) and who pays for API usage. Slides part 1 do not mention API access or credits; see the open TA questions in [course-overview.md](../course/course-overview.md) and ask whether a specific LLM provider is expected.
- Would the course accept a non-A2UI generative-UI approach (DIY typed widgets, AI SDK, CopilotKit) if A2UI proves too immature? Nothing in the slides requires A2UI; it is the team's own choice.
- Hosting for the demo (local vs hosted URL) affects SSE through proxies, CORS and API-key handling.
- swisstopo FSDI terms and fair-use limits for tiles in a public demo.
- If Para-Oracle should ever run inside Claude or ChatGPT instead of its own web app, MCP Apps is the standard; the repo data could be exposed as an MCP server either way.

## Related docs

- [meetings.md](meetings.md): team decisions (A2UI choice, meeting #1).
- [data-sources.md](data-sources.md): weather, wind, sites, airspace and map data sources.
- [data-pipeline.md](data-pipeline.md): existing scripts, output schemas, data-quality issues.
- [interview-guide.md](interview-guide.md): user interviews that should shape which widgets matter.
- [../course/course-overview.md](../course/course-overview.md): schedule, deliverables, grading, requirements.
- [../course/paper-writing-guide.md](../course/paper-writing-guide.md): paper outline (where the template-vs-free-form experiment would go).
