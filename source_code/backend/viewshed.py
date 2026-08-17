import os
import math
import numpy as np
import mercantile
import rasterio
from rasterio.features import rasterize
from rasterio.transform import Affine
import psycopg2
import shapely.wkb
from PIL import Image, ImageDraw, ImageFilter
import base64
import io

import sys
if getattr(sys, 'frozen', False):
    EXE_DIR = os.path.dirname(sys.executable)
    DIRECTORY = os.path.abspath(os.path.join(EXE_DIR, 'NEW GIS DATA'))
else:
    DIRECTORY = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'NEW GIS DATA'))
DB_URL = "postgresql://gisuser:gispassword@localhost:5432/gisdata"

def lnglat_to_meters(lng, lat):
    x = lng * 20037508.34 / 180
    y = math.log(math.tan((90 + lat) * math.pi / 360)) / (math.pi / 180)
    y = y * 20037508.34 / 180
    return x, y

def meters_to_lnglat(x, y):
    lng = (x / 20037508.34) * 180
    y_deg = (y / 20037508.34) * 180
    lat = 180 / math.pi * (2 * math.atan(math.exp(y_deg * math.pi / 180)) - math.pi / 2)
    return lng, lat

def calculate_viewshed(lat, lon, radius_m=5000, observer_height=1.8, target_height=0.0):
    # 1. Get the center tile at Z=14
    center_tile = mercantile.tile(lon, lat, 14)
    
    # 2. Build a 3x3 grid (1536 x 1536) of elevation data
    grid = np.full((1536, 1536), np.nan, dtype=np.float32)
    
    for dy in [-1, 0, 1]:
        for dx in [-1, 0, 1]:
            tz = 14
            tx = center_tile.x + dx
            ty = center_tile.y + dy
            
            tif_filename = f"elevation_{tz}_{tx}_{ty}.tif"
            tif_path = os.path.join(DIRECTORY, "elevation", tif_filename)
            
            y_start = (dy + 1) * 512
            x_start = (dx + 1) * 512
            
            if os.path.exists(tif_path):
                with rasterio.open(tif_path) as src:
                    elev = src.read(1).astype(np.float32)
                    nodata = src.nodata
                    if nodata is not None:
                        elev[elev == nodata] = np.nan
                    grid[y_start:y_start+512, x_start:x_start+512] = elev

    # Replace any remaining NaNs with mean terrain elevation
    valid_mean = np.nanmean(grid) if not np.isnan(grid).all() else 1500.0
    grid[np.isnan(grid)] = valid_mean
                    
    # 3. Find observer pixel coordinates in the grid
    bounds = mercantile.bounds(center_tile)
    # Latitude in Web Mercator is not linear! mercantile handles it by projecting to web mercator
    # But since the tile is small, linear interpolation of lat/lon is close enough, 
    # OR better yet, convert everything to web mercator X/Y.
    
    obs_x, obs_y = lnglat_to_meters(lon, lat)
    west_m, south_m = lnglat_to_meters(bounds.west, bounds.south)
    east_m, north_m = lnglat_to_meters(bounds.east, bounds.north)
    
    tile_width_m = east_m - west_m
    tile_height_m = north_m - south_m
    
    # Pixel coordinates relative to the center tile (0 to 512)
    px = int(512 * (obs_x - west_m) / tile_width_m)
    py = int(512 * (north_m - obs_y) / tile_height_m) # Y is flipped
    
    # Observer coordinates in the 1536x1536 grid
    obs_px = 512 + px
    obs_py = 512 + py
    
    # Calculate radius in pixels
    resolution_x = tile_width_m / 512.0
    resolution_y = tile_height_m / 512.0
    resolution = (resolution_x + resolution_y) / 2.0
    
    radius_pixels = int(radius_m / resolution)
    
    # --- BUILDING AND TREE PHYSICS ---
    # Construct the bounding box of the full 3x3 grid
    grid_west_m = west_m - tile_width_m
    grid_north_m = north_m + tile_height_m
    grid_east_m = east_m + tile_width_m
    grid_south_m = south_m - tile_height_m
    
    grid_lon_west, grid_lat_south = meters_to_lnglat(grid_west_m, grid_south_m)
    grid_lon_east, grid_lat_north = meters_to_lnglat(grid_east_m, grid_north_m)
    
    transform = Affine.translation(grid_west_m, grid_north_m) * Affine.scale(resolution_x, -resolution_y)
    
    obstacles = np.zeros((1536, 1536), dtype=np.float32)
    
    try:
        shapes = []
        import sqlite3
        import mapbox_vector_tile
        import gzip
        
        # Loop through the 3x3 grid tiles again to fetch vector data
        for dy in [-1, 0, 1]:
            for dx in [-1, 0, 1]:
                tz = 14
                tx = center_tile.x + dx
                ty = center_tile.y + dy
                tms_y = (2 ** tz) - 1 - ty
                
                offset_x = (dx + 1) * 512
                offset_y = (dy + 1) * 512
                scale = 512.0 / 4096.0
                
                # Fetch Buildings
                b_mbtiles = os.path.join(DIRECTORY, "buildings.mbtiles")
                if os.path.exists(b_mbtiles):
                    try:
                        conn = sqlite3.connect(f"file:{b_mbtiles}?mode=ro", uri=True)
                        c = conn.cursor()
                        c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (tz, tx, tms_y))
                        row = c.fetchone()
                        conn.close()
                        
                        if row and row[0]:
                            data = row[0]
                            if data.startswith(b'\x1f\x8b'):
                                data = gzip.decompress(data)
                            decoded = mapbox_vector_tile.decode(data, y_coord_down=True)
                            for layer_name, layer_data in decoded.items():
                                if not isinstance(layer_data, dict):
                                    continue
                                features = layer_data.get('features') or []
                                for feat in features:
                                    geom = feat.get('geometry')
                                    if not geom:
                                        continue
                                    props = feat.get('properties') or {}
                                    area = props.get('area_in_meters') or 0
                                    height = min(14.0, 3.5 + (area / 200.0) * 3.5)
                                    
                                    new_coords = []
                                    if geom['type'] == 'Polygon':
                                        for ring in geom['coordinates']:
                                            new_coords.append([((px * scale) + offset_x, (py * scale) + offset_y) for px, py in ring])
                                        shapes.append(({'type': 'Polygon', 'coordinates': new_coords}, height))
                                    elif geom['type'] == 'MultiPolygon':
                                        for poly in geom['coordinates']:
                                            new_poly = []
                                            for ring in poly:
                                                new_poly.append([((px * scale) + offset_x, (py * scale) + offset_y) for px, py in ring])
                                            new_coords.append(new_poly)
                                        shapes.append(({'type': 'MultiPolygon', 'coordinates': new_coords}, height))
                    except Exception as e:
                        pass
                
                # Fetch Trees
                t_mbtiles = os.path.join(DIRECTORY, "trees.mbtiles")
                if os.path.exists(t_mbtiles):
                    try:
                        conn = sqlite3.connect(f"file:{t_mbtiles}?mode=ro", uri=True)
                        c = conn.cursor()
                        c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (tz, tx, tms_y))
                        row = c.fetchone()
                        conn.close()
                        
                        if row and row[0]:
                            data = row[0]
                            if data.startswith(b'\x1f\x8b'):
                                data = gzip.decompress(data)
                            decoded = mapbox_vector_tile.decode(data, y_coord_down=True)
                            for layer_name, layer_data in decoded.items():
                                if not isinstance(layer_data, dict):
                                    continue
                                features = layer_data.get('features') or []
                                for feat in features:
                                    geom = feat.get('geometry')
                                    if not geom or geom.get('type') != 'Point':
                                        continue
                                    coords = geom.get('coordinates')
                                    if not coords or len(coords) < 2:
                                        continue
                                    px, py = coords[0], coords[1]
                                    sx = (px * scale) + offset_x
                                    sy = (py * scale) + offset_y
                                    
                                    # Pseudo random height match for tree canopy (6m to 12m)
                                    seed = int(abs(sx * 1000) + abs(sy * 1000))
                                    height = 6.0 + (seed % 7)
                                    
                                    r = 2.5 # Square buffer of 2.5 pixels (~4 meters)
                                    poly = {'type': 'Polygon', 'coordinates': [[
                                        (sx-r, sy-r), (sx+r, sy-r), (sx+r, sy+r), (sx-r, sy+r), (sx-r, sy-r)
                                    ]]}
                                    shapes.append((poly, height))
                    except Exception as e:
                        pass
        
        if shapes:
            obstacles = rasterize(
                shapes,
                out_shape=(1536, 1536),
                transform=Affine.identity(),
                fill=0,
                all_touched=True,
                dtype=np.float32
            )
            
            # Dilate obstacles to merge individual trees into solid canopies
            obs_img = Image.fromarray(obstacles)
            print(f"Added {len(shapes)} obstacles to viewshed grid!")
    except Exception as e:
        print(f"Error incorporating physics: {e}")

    # Separate bare terrain from obstacle height
    terrain_grid = grid.copy()
    obstacle_top_grid = grid + obstacles
    
    # Ensure observer is within bounds
    if obs_px < 0 or obs_px >= 1536 or obs_py < 0 or obs_py >= 1536:
        return [] # Outside our 3x3 grid
        
    obs_terrain_z = terrain_grid[obs_py, obs_px]
    
    # If the user clicks ON a building or tree, elevate them to the roof/canopy!
    obs_obstacle_h = obstacles[obs_py, obs_px]
    observer_z = obs_terrain_z + obs_obstacle_h + observer_height
    
    # 4. Perform 360-degree radial sweep
    visible_grid = np.zeros((1536, 1536), dtype=np.uint8)
    
    # Ray-cast 7200 radial lines to prevent starburst aliasing
    num_rays = 7200
    for angle_deg in np.linspace(0, 360, num_rays, endpoint=False):
        angle_rad = math.radians(angle_deg)
        cos_a = math.cos(angle_rad)
        sin_a = math.sin(angle_rad)
        
        max_slope = -float('inf')
        
        # Step pixel by pixel along the ray
        for d_half in range(1, radius_pixels * 2):
            d = d_half / 2.0
            cx = int(obs_px + d * cos_a)
            cy = int(obs_py + d * sin_a)
            
            if cx < 0 or cx >= 1536 or cy < 0 or cy >= 1536:
                break
                
            dist_m = max(0.1, d * resolution)
            
            # 1. Slope to target ground point
            target_z = terrain_grid[cy, cx] + target_height
            slope_target = (target_z - observer_z) / dist_m
            
            # 2. Slope to obstacle top at this cell
            obstacle_z = obstacle_top_grid[cy, cx]
            slope_obstacle = (obstacle_z - observer_z) / dist_m
            
            # Ground cell is visible if target slope clears all previous obstacles AND cell has no building/tree sitting on it
            if slope_target >= max_slope and obstacles[cy, cx] == 0:
                visible_grid[cy, cx] = 102 # 40% opacity red
                
            # Update max slope with the obstacle top height
            if slope_obstacle > max_slope:
                max_slope = slope_obstacle

    # Fill tiny aliasing gaps in the visible grid (ray divergence)
    vis_img = Image.fromarray(visible_grid)
    vis_img = vis_img.filter(ImageFilter.MaxFilter(3))
    visible_grid = np.array(vis_img)
    

    # Create RGBA image from the visible grid
    rgba_grid = np.zeros((1536, 1536, 4), dtype=np.uint8)
    rgba_grid[..., 0] = 255 # R
    rgba_grid[..., 1] = 50  # G
    rgba_grid[..., 2] = 50  # B
    rgba_grid[..., 3] = visible_grid # A
    
    img = Image.fromarray(rgba_grid, 'RGBA')
    # Apply Gaussian blur for smooth radar-like glowing edges
    img = img.filter(ImageFilter.GaussianBlur(radius=3))
    
    # Convert image to base64
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode("utf-8")
    
    # Calculate corner coordinates of the grid
    nw_lon, nw_lat = meters_to_lnglat(grid_west_m, grid_north_m)
    ne_lon, ne_lat = meters_to_lnglat(grid_east_m, grid_north_m)
    se_lon, se_lat = meters_to_lnglat(grid_east_m, grid_south_m)
    sw_lon, sw_lat = meters_to_lnglat(grid_west_m, grid_south_m)
    
    # Calculate Coverage Area in km2
    area_per_pixel_m2 = ((grid_east_m - grid_west_m) * (grid_north_m - grid_south_m)) / (1536 * 1536)
    visible_pixels = np.sum(visible_grid > 0)
    coverage_km2 = (visible_pixels * area_per_pixel_m2) / 1000000.0

    return {
        "image": f"data:image/png;base64,{img_str}",
        "coordinates": [
            [nw_lon, nw_lat], # Top-left
            [ne_lon, ne_lat], # Top-right
            [se_lon, se_lat], # Bottom-right
            [sw_lon, sw_lat]  # Bottom-left
        ],
        "radius_km": f"{radius_m / 1000.0:.1f}",
        "coverage_km2": f"{coverage_km2:.1f}",
        "elevation_m": f"{int(observer_z)}"
    }
