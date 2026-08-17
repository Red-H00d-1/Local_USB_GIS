# Tactical GIS (v4.2)

A proof of concept for a LoS style tactical GIS application that can be run on a USB to be running and processing Local map data without needing Cloud compute.
Tactical GIS is an offline-capable, high-performance tactical mapping and line-of-sight (Viewshed) analysis tool designed for operational planning.

## 🚀 Features

*   **Fully Offline Capable**: Serves custom elevation, satellite, and vector tiles (buildings, roads, contours) from a local backend without requiring an internet connection.
*   **3D Map Engine**: Uses MapLibre GL JS to render terrain in 3D, providing a highly responsive spatial experience.
*   **Multi-Observer Viewshed Analysis**: 
    *   Place up to 4 independent observers (OP ALPHA, BRAVO, CHARLIE, DELTA).
    *   Simulate accurate Line-of-Sight (LOS) based on raw terrain elevation data.
    *   Tree canopy and building heights are automatically factored into the physics calculations for highly realistic occlusion.
*   **Dynamic Measurement Tool**: Accurately measure ground distance between multiple waypoints using a polyline tool.
*   **3D Building Classification**: Buildings are extruded based on footprint and dynamically color-coded by size (Small footprint = Slate, Mid-rise = Blue, High-rise = Amber).
*   **Context Menu Integrations**: Right-click anywhere on the map to easily place viewshed observers, copy exact coordinates, or view telemetry.

## ⚙️ Architecture

The application is built on a split-stack architecture, packaged into a single PyInstaller executable for seamless deployment.

*   **Backend**: Python + `aiohttp` web server. 
    *   Serves standard vector (`.pbf`) and raster (`.png`) tiles.
    *   Handles heavy physics computations for the Viewshed endpoint using `rasterio` and NumPy, returning a transparent alpha-masked PNG overlay.
*   **Frontend**: React + TypeScript + MapLibre GL JS.
    *   Maintains multi-observer state and renders layers dynamically.
    *   Utilizes a custom UI built with Vanilla CSS for a premium dark-mode aesthetic.

## 🛠️ Usage & Operations

### 1. Launching the App
Simply run `TacticalGIS.exe`. A lightweight backend server will start locally on port `8081`, and the interface will be accessible via any modern web browser at `http://localhost:8081`. 

> **Note:** The backend is heavily optimized but viewshed calculations across massive areas may take 10-15 seconds to compute depending on CPU performance.

### 2. Viewshed Analysis
1. Right-click anywhere on the map and select **"Set Viewshed Here"**.
2. Alternatively, use the **Sidebar** on the left to activate an observer (e.g., OP ALPHA), set its radius, and adjust the observer height (elevation).
3. The map will compute the LOS and overlay a green radar-like layer indicating visible areas. 
4. The sidebar will update with real-time coverage statistics (km²) and the exact elevation of the observer's location.

### 3. Measuring Distances
1. Click the **Measure** button (ruler icon) in the Top Navigation Bar.
2. The cursor will change to a crosshair. Click points on the map to draw a path.
3. A live HUD will appear next to the cursor displaying the total distance in meters (or kilometers).
4. Click **Clear** in the Top Bar to reset the measurement.

## 🛑 Troubleshooting & Known Issues

*   **Missing Satellite Tiles at Edges**: If a massive dark blue square appears on the outer edges of the map, this indicates the camera has moved beyond the bounds of the locally cached satellite dataset.
*   **High Memory Usage**: Ensure that previous instances of `TacticalGIS.exe` are fully closed before starting a new session. Running multiple instances simultaneously will cause port conflicts (8081) and heavy memory pressure, which can crash the browser or system.

---
*Version 4.2 - Developed for Tactical Operations*
>>>>>>> a11e459 (Initial commit: Tactical GIS V2 USB)
