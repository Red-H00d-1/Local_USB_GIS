# 🗺️ Tactical GIS (v4.2) - User Guide

Welcome to the **Tactical GIS** platform! This application is designed to provide high-performance, fully offline 3D mapping and Line-of-Sight (Viewshed) analysis directly from a USB drive. 

Because it requires zero cloud compute and zero internet connection, it is ideal for secure, field-deployed operational planning.

---

## 💾 1. Installation & USB Setup

This application is packaged as a completely standalone Windows executable. It does not require you to install Python, Node.js, or any background databases.

To run the application, your USB drive (or local folder) **must** contain the following exact structure:

```text
USB_Drive/
├── TacticalGIS.exe       <-- The main application binary
└── NEW GIS DATA/         <-- The folder containing offline map data
    ├── buildings.mbtiles
    ├── elevation.mbtiles
    ├── roads.mbtiles
    ├── trees.mbtiles
    └── satellite/        <-- (Optional) Offline satellite imagery PNGs
```

> **IMPORTANT**: The application relies on massive offline datasets (Mapbox Vector Tiles and raw elevation data). The `NEW GIS DATA` folder must be placed in the *exact same directory* as `TacticalGIS.exe` for the map to load.

---

## 🚀 2. Launching the Platform

1. **Plug in your USB drive** to any Windows machine.
2. Double-click **`TacticalGIS.exe`**.
3. A terminal window will briefly appear as the local server initializes and pre-loads the background caches.
4. Your default web browser will automatically open to `http://localhost:8081`.

*(Note: If Windows Firewall prompts you for network access, you can safely **Allow Access** to let the backend communicate with your local browser).*

---

## 🎯 3. Core Features & Usage

### 👁️ Line-of-Sight (Viewshed) Analysis
The core feature of Tactical GIS is its ability to calculate raw, physics-based line-of-sight occlusions using the offline elevation data and 3D terrain.

* **Quick Placement:** Right-click anywhere on the 3D map and select **"Set Viewshed Here"**.
* **Precision Placement:** Open the left Sidebar, select an observer (e.g., OP ALPHA), set your desired observation radius (meters) and height above ground, then click "Place Observer". 
* **Calculation:** The map will compute the LOS. A translucent green radar overlay will appear indicating all terrain visible from that exact coordinate. Areas blocked by hills, buildings, or tree canopy will remain dark.

### 📏 Distance Measurement
* Click the **Ruler Icon** (Measure) in the top navigation bar.
* Your cursor will change to a crosshair. Click points on the map to draw an operational route or perimeter.
* A live HUD will track the cursor, displaying the total distance in meters/kilometers.
* Click **Clear** in the top bar to remove the route.

### 🏢 3D Building Intelligence
* Buildings are automatically extruded into 3D space based on their real-world footprint.
* **Color Coding:** Buildings are intelligently color-coded based on structural size (e.g., Slate for small footprints, Blue for mid-rise, Amber for large infrastructure) to help quickly identify operational landmarks.

---

## 🛠️ 4. Troubleshooting

* **Map is completely black / loading endlessly:** Double-check that your `NEW GIS DATA` folder is in the same directory as the `.exe`. If the `.mbtiles` files are missing, the map cannot render.
* **"Address already in use" Error:** The backend server runs on port `8081`. Ensure no other applications (like a local web server) are using port 8081 before launching `TacticalGIS.exe`.
* **Viewshed takes a long time:** Viewshed calculations across massive radii (e.g., >3km) require intense CPU processing. It may take 5–15 seconds to compute depending on the hardware of the host computer.

---

*Built for operational readiness. Secure, fast, and fully offline.*
