# Tactical GIS v4.2 — Improvement Plan

A structured roadmap to upgrade Tactical GIS from a working prototype to a robust, field-ready tactical GIS tool. Objectives are grouped into three phases ordered by priority: stability first, then functionality, then polish.

---

## Phase 1 — Critical Fixes (Stability & Correctness)
> These are broken or misleading today. Fix before shipping anything new.

### Objective 1.1 — Live Viewshed Sidebar Stats
**Problem:** The Viewshed panel shows hardcoded values (`Radius: 15km`, `Coverage: 142km²`, `Elevation: 2480m`). These never change even when a pin is placed and a real viewshed is computed.

**Fix:**
- Lift `viewshedData` state up to `App.tsx` and pass computed metadata back into `Sidebar.tsx` as props.
- Backend `/viewshed` response already returns geometry — add `elevation`, `radius_km`, and `coverage_km2` fields to the JSON response.
- Wire those values into the sidebar control rows, replacing hardcoded strings.

**Files:** `serve_tiles.py`, `Sidebar.tsx`, `App.tsx`, `MapContainer.tsx`

---

### Objective 1.2 — Working Terrain Z-Scale Slider
**Problem:** The "Terrain Elevation (Z-Scale 2.1x)" slider in the sidebar has no `onChange` handler. It does nothing.

**Fix:**
- Add `terrainExaggeration: number` state to `App.tsx`, defaulting to `2.1`.
- Pass it as a prop to `MapContainer` and call `mapRef.current.getMap().setTerrain({ source: 'terrain-source', exaggeration: val })` on change.
- Update the slider label to reflect the live value (e.g. `Z-Scale 1.4x`).

**Files:** `Sidebar.tsx`, `MapContainer.tsx`, `App.tsx`

---

### Objective 1.3 — Tile Server Async Stability (Kill ERR_ABORTED)
**Problem:** Roads and trees vector tiles intermittently abort (`net::ERR_ABORTED`). The tile handler blocks the single-threaded HTTP server during SQLite reads, causing browser requests to timeout.

**Fix:**
- Migrate the tile server from `http.server.BaseHTTPRequestHandler` to `aiohttp` with fully async request handlers.
- Wrap all SQLite reads in `asyncio.to_thread()` to prevent event loop blocking.
- Add `@lru_cache` for roads, buildings, and trees tiles (matching existing elevation cache pattern).

**Files:** `serve_tiles.py`

---

## Phase 2 — Feature Additions (Functionality)
> Add these once Phase 1 is solid.

### Objective 2.1 — Multiple Viewshed Sources
**Problem:** The "Source" dropdown only has "OP ALPHA". Multi-observer comparison is the most tactically valuable feature of a viewshed tool.

**Implementation:**
- Allow up to 4 simultaneous pins, each identified as OP ALPHA / BRAVO / CHARLIE / DELTA.
- Each pin triggers its own `/viewshed` request and renders a separate image overlay in a distinct color (green, yellow, blue, purple).
- Sidebar source dropdown cycles between observers; selecting one highlights that pin and shows its stats.

**Files:** `MapContainer.tsx`, `Sidebar.tsx`, `App.tsx`, `serve_tiles.py`

---

### Objective 2.2 — Right-Click Context Menu
**Problem:** Right-click only rotates the camera. There is no quick action menu.

**Implementation:**
- Intercept `contextmenu` event on the map canvas.
- Render a small floating menu at cursor position with options:
  - `📍 Set Viewshed Here`
  - `📋 Copy Coordinates`
  - `📏 Measure from Pin` (requires Obj 2.3)
- Dismiss on any other click.

**Files:** `MapContainer.tsx`, new `ContextMenu.tsx`, `MapContainer.css`

---

### Objective 2.3 — Distance Measurement Tool
**Problem:** No way to measure distances between two points on the map.

**Implementation:**
- Add a "Measure" toggle button to the TopBar.
- When active, clicks add GeoJSON waypoints and draw a polyline using a MapLibre `GeoJSON` source.
- Compute geodesic distance (using turf.js or a small haversine helper) and display a running total in a small HUD.
- Double-click or toggle off to clear.

**Files:** `MapContainer.tsx`, `TopBar.tsx`

---

### Objective 2.4 — Building Color-Code by Height
**Problem:** All buildings render as flat grey. Height variation is invisible, making the 3D view hard to read.

**Implementation:**
- Change `fill-extrusion-color` from a static `#94a3b8` to a MapLibre expression that interpolates color by estimated height:
  - Short (< 6m): `#1e3a5f` (dark slate)
  - Medium (6–20m): `#2563eb` (blue)
  - Tall (> 20m): `#f59e0b` (amber)
- This is a single paint expression change — zero backend work required.

**Files:** `MapContainer.tsx`

---

## Phase 3 — Polish & Performance
> Final layer of refinement.

### Objective 3.1 — Export Map Screenshot
**Implementation:**
- Add an "Export PNG" button to the TopBar.
- Call `map.getCanvas().toDataURL('image/png')` and trigger a browser download.
- Optionally overlay the HUD data (coordinates, zoom, timestamp) using a canvas 2D composite before download.

**Files:** `MapContainer.tsx`, `TopBar.tsx`

---

### Objective 3.2 — Tile Preloading on Startup
**Implementation:**
- On server startup, compute the tile coordinates for the most common viewport (zoom 12–14 around the dataset center) and pre-populate the `lru_cache` for elevation, roads, and buildings.
- This ensures the very first pan is smooth with no loading gaps.

**Files:** `serve_tiles.py`

---

### Objective 3.3 — Snap Pin to Road Network
**Implementation:**
- On pin placement, query the roads `.mbtiles` for the nearest road geometry within 200m using Shapely's nearest-point function.
- Snap the marker to that point and update the viewshed origin accordingly.
- This is more tactically realistic (observers are typically on roads/paths).

**Files:** `serve_tiles.py`, `MapContainer.tsx`

---

## Summary Table

| # | Objective | Phase | Effort | Impact |
|---|-----------|-------|--------|--------|
| 1.1 | Live Viewshed Sidebar Stats | 1 | Small | 🔴 High |
| 1.2 | Working Z-Scale Slider | 1 | Tiny | 🔴 High |
| 1.3 | Async Tile Server / Kill ERR_ABORTED | 1 | Medium | 🔴 High |
| 2.1 | Multiple Viewshed Sources | 2 | Large | 🟡 Medium |
| 2.2 | Right-Click Context Menu | 2 | Small | 🟡 Medium |
| 2.3 | Distance Measurement Tool | 2 | Medium | 🟡 Medium |
| 2.4 | Building Color-Code by Height | 2 | Tiny | 🟢 Polish |
| 3.1 | Export Map Screenshot | 3 | Small | 🟢 Polish |
| 3.2 | Tile Preloading on Startup | 3 | Small | 🟢 Polish |
| 3.3 | Snap Pin to Road Network | 3 | Medium | 🟢 Polish |

---

## Open Questions

> [!IMPORTANT]
> **Multi-observer (Obj 2.1):** Should all 4 viewsheds be computed simultaneously or one at a time? Simultaneous gives the best UX but requires the backend to handle 4 concurrent heavy computations.

> [!IMPORTANT]
> **Async Migration (Obj 1.3):** Migrating to `aiohttp` changes the server architecture significantly. Should we do a full migration or just add a thread pool executor as a lighter-touch fix?

> [!NOTE]
> **Snap-to-Road (Obj 3.3):** Snapping requires Shapely geometry operations on the vector tile data at request time. If the roads dataset is very large this could add latency. We may want to pre-index road centrelines on startup instead.
