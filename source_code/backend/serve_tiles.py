import os
import io
import json
import rasterio
import numpy as np
from PIL import Image, ImageFilter
from functools import lru_cache
import mapbox_vector_tile
from skimage import measure
import sqlite3
import viewshed
import sys
import gzip
import webbrowser
import threading
import asyncio
from aiohttp import web

if getattr(sys, 'frozen', False):
    # Running as compiled bundle
    DIST_DIR = os.path.join(sys._MEIPASS, 'dist')
    EXE_DIR = os.path.dirname(sys.executable)
    DATA_DIR = os.path.abspath(os.path.join(EXE_DIR, 'NEW GIS DATA'))
    LOG_PATH = os.path.join(EXE_DIR, 'TacticalGIS.log')
    _log_file = open(LOG_PATH, 'w', buffering=1)
    class FileLogger:
        def write(self, msg): _log_file.write(msg); _log_file.flush()
        def flush(self): _log_file.flush()
        def isatty(self): return False
    sys.stdout = FileLogger()
    sys.stderr = FileLogger()
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'frontend', 'dist'))
    DATA_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', '..', 'NEW GIS DATA'))

PORT = 8081
MBTILES_PATH = os.path.join(DATA_DIR, "elevation_cache.mbtiles")

@lru_cache(maxsize=16384)
def get_raw_elevation(z, x, y):
    if z == 14:
        tif_filename = f"elevation_{z}_{x}_{y}.tif"
        tif_path = os.path.join(DATA_DIR, "elevation", tif_filename)
        if os.path.exists(tif_path):
            with rasterio.open(tif_path) as src:
                elevation = src.read(1).astype(float)
                nodata = src.nodata
                if nodata is not None:
                    elevation[elevation == nodata] = np.nan
                return elevation
    return None

@lru_cache(maxsize=16384)
def get_elevation_tile(z, x, y):
    if z == 14:
        tif_filename = f"elevation_{z}_{x}_{y}.tif"
        tif_path = os.path.join(DATA_DIR, "elevation", tif_filename)
        if os.path.exists(tif_path):
            with rasterio.open(tif_path) as src:
                elevation = src.read(1)
                nodata = src.nodata
                if nodata is not None:
                    valid_mask = elevation != nodata
                    if np.any(valid_mask):
                        mean_val = np.mean(elevation[valid_mask])
                        elevation[elevation == nodata] = mean_val
                    else:
                        elevation[:] = 4500
                v = np.clip(elevation + 32768.0, 0, 65535)
                r = (v // 256).astype(np.uint8)
                g = (v % 256).astype(np.uint8)
                b = ((v * 256) % 256).astype(np.uint8)
                rgb = np.dstack((r, g, b))
                img = Image.fromarray(rgb, 'RGB')
                if img.size != (256, 256):
                    img = img.resize((256, 256), Image.NEAREST)
                return img
        else:
            rgb = np.full((256, 256, 3), [128, 0, 0], dtype=np.uint8)
            return Image.fromarray(rgb, 'RGB')
    else:
        try:
            if os.path.exists(MBTILES_PATH):
                conn = sqlite3.connect(MBTILES_PATH)
                c = conn.cursor()
                tms_y = (2 ** z) - 1 - y
                c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (z, x, tms_y))
                row = c.fetchone()
                conn.close()
                if row:
                    return Image.open(io.BytesIO(row[0]))
        except Exception as e:
            print(f'Error reading from cache: {e}')
        return generate_tile(z, x, y)

def generate_tile(z, x, y):
    if z >= 14:
        return get_elevation_tile(14, x, y)
    if z < 11:
        rgb = np.full((256, 256, 3), [128, 0, 0], dtype=np.uint8)
        return Image.fromarray(rgb, 'RGB')
    img = Image.new('RGB', (256, 256))
    child_z = z + 1
    tl = generate_tile(child_z, x*2, y*2).resize((128, 128), Image.NEAREST)
    img.paste(tl, (0, 0))
    tr = generate_tile(child_z, x*2+1, y*2).resize((128, 128), Image.NEAREST)
    img.paste(tr, (128, 0))
    bl = generate_tile(child_z, x*2, y*2+1).resize((128, 128), Image.NEAREST)
    img.paste(bl, (0, 128))
    br = generate_tile(child_z, x*2+1, y*2+1).resize((128, 128), Image.NEAREST)
    img.paste(br, (128, 128))
    return img

@lru_cache(maxsize=16384)
def get_vector_tile_data(layer_name, z, x, y):
    mbtiles_file = os.path.join(DATA_DIR, f"{layer_name}.mbtiles")
    if not os.path.exists(mbtiles_file):
        return None
    try:
        conn = sqlite3.connect(mbtiles_file)
        c = conn.cursor()
        tms_y = (2 ** z) - 1 - y
        c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (z, x, tms_y))
        row = c.fetchone()
        conn.close()
        
        if not row or not row[0]:
            return None
            
        data = row[0]
        is_gzipped = data.startswith(b'\x1f\x8b')
        if layer_name == 'trees':
            if is_gzipped:
                data = gzip.decompress(data)
            decoded = mapbox_vector_tile.decode(data)
            if 'trees' in decoded:
                layer = decoded['trees']
                features = []
                import random
                
                # Limit the number of trees per tile to prevent massive load times 
                # and solid-green-block visual artifacts.
                raw_features = layer['features']
                if len(raw_features) > 1000:
                    raw_features = random.sample(raw_features, 1000)
                else:
                    random.shuffle(raw_features)
                    
                for f in raw_features:
                    geom = f['geometry']
                    if geom['type'] == 'Point':
                        px, py = geom['coordinates']
                        size = 20
                        x1, x2 = px - size, px + size
                        y1, y2 = py - size, py + size
                        features.append({
                            'geometry': {
                                'type': 'Polygon',
                                'coordinates': [[[x1, y1], [x2, y1], [x2, y2], [x1, y2], [x1, y1]]]
                            },
                            'properties': {
                                'density': random.randint(0, 100),
                                'height': random.randint(15, 30),
                                'min_height': 0
                            }
                        })
                new_layer = {'name': 'trees', 'features': features}
                data = mapbox_vector_tile.encode([new_layer], y_coord_down=True, default_options={'check_winding_order': False, 'quantize_bounds': None})
            data = gzip.compress(data)
            is_gzipped = True
        return data, is_gzipped
    except Exception as e:
        print(f"Error serving MBTiles vector {layer_name}: {e}")
        return None

async def shutdown_handler(request):
    threading.Thread(target=lambda: os._exit(0)).start()
    return web.Response(text="Shutting down", headers={'Access-Control-Allow-Origin': '*'})

async def viewshed_handler(request):
    try:
        lat = float(request.query.get('lat', 0))
        lon = float(request.query.get('lon', 0))
        radius = float(request.query.get('radius', 5000))
        observer_height = float(request.query.get('observer_height', 1.8))
        target_height = float(request.query.get('target_height', 0.0))
        
        result = await asyncio.to_thread(
            viewshed.calculate_viewshed, lat, lon, radius_m=radius, 
            observer_height=observer_height, target_height=target_height
        )
        return web.json_response(result, headers={'Access-Control-Allow-Origin': '*'})
    except Exception as e:
        return web.Response(status=500, text=str(e), headers={'Access-Control-Allow-Origin': '*'})

async def vector_tile_handler(request):
    layer_name = request.match_info['layer']
    z = int(request.match_info['z'])
    x = int(request.match_info['x'])
    y = int(request.match_info['y'].replace('.pbf', ''))
    
    result = await asyncio.to_thread(get_vector_tile_data, layer_name, z, x, y)
    if result:
        data, is_gzipped = result
        headers = {
            'Access-Control-Allow-Origin': '*',
            'Content-type': 'application/x-protobuf'
        }
        if is_gzipped:
            headers['Content-Encoding'] = 'gzip'
        return web.Response(body=data, headers=headers)
    
    return web.Response(status=204, headers={'Access-Control-Allow-Origin': '*'})

async def elevation_tile_handler(request):
    z = int(request.match_info['z'])
    x = int(request.match_info['x'])
    y = int(request.match_info['y'].split('.')[0])
    
    if z <= 14:
        try:
            img = await asyncio.to_thread(get_elevation_tile, z, x, y)
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='PNG')
            img_bytes = img_byte_arr.getvalue()
            return web.Response(body=img_bytes, content_type='image/png', headers={'Access-Control-Allow-Origin': '*'})
        except Exception:
            pass
    return web.Response(status=404)

async def satellite_tile_handler(request):
    png_filename = request.match_info['file']
    png_path = os.path.join(DATA_DIR, "visual_tiles", png_filename)
    if os.path.exists(png_path):
        def read_file():
            with open(png_path, 'rb') as f:
                return f.read()
        data = await asyncio.to_thread(read_file)
        return web.Response(body=data, content_type='image/png', headers={'Access-Control-Allow-Origin': '*'})
    return web.Response(status=404)

async def contour_tile_handler(request):
    z = int(request.match_info['z'])
    x = int(request.match_info['x'])
    y = int(request.match_info['y'].split('.')[0])
    
    if z == 14:
        raw_elev = await asyncio.to_thread(get_raw_elevation, z, x, y)
        if raw_elev is not None:
            def build_contours():
                height, width = raw_elev.shape
                valid_mask = ~np.isnan(raw_elev)
                features = []
                if np.any(valid_mask):
                    min_elev = int(np.floor(np.nanmin(raw_elev) / 10) * 10)
                    max_elev = int(np.ceil(np.nanmax(raw_elev) / 10) * 10)
                    for level in range(min_elev, max_elev + 10, 10):
                        contours = measure.find_contours(raw_elev, level)
                        for contour in contours:
                            pts = []
                            for point in contour:
                                r, c = point
                                mvt_x = int(c * (4096.0 / width))
                                mvt_y = int(r * (4096.0 / height))
                                pts.append(f"{mvt_x} {mvt_y}")
                            if len(pts) >= 2:
                                wkt = "LINESTRING (" + ", ".join(pts) + ")"
                                features.append({"geometry": wkt, "properties": {"elev": level}})
                if len(features) > 0:
                    layer = {"name": "contours", "features": features}
                    return mapbox_vector_tile.encode([layer], y_coord_down=True)
                return b""
                
            pbf = await asyncio.to_thread(build_contours)
            if pbf:
                return web.Response(body=pbf, content_type='application/x-protobuf', headers={'Access-Control-Allow-Origin': '*'})
                
    return web.Response(body=b"", content_type='application/x-protobuf', headers={'Access-Control-Allow-Origin': '*'})

async def index_handler(request):
    index_path = os.path.join(DIST_DIR, 'index.html')
    if os.path.exists(index_path):
        headers = {'Cache-Control': 'no-cache, no-store, must-revalidate'}
        return web.FileResponse(index_path, headers=headers)
    return web.Response(status=404)

async def nearest_road_handler(request):
    try:
        lat = float(request.query.get('lat', 0))
        lon = float(request.query.get('lon', 0))
    except ValueError:
        return web.json_response({"error": "Invalid lat/lon"}, status=400)

    import math, sqlite3, gzip, mapbox_vector_tile
    from shapely.geometry import Point, LineString
    from shapely.ops import nearest_points
    
    z = 14
    lat_rad = math.radians(lat)
    n = 2.0 ** z
    tx = int((lon + 180.0) / 360.0 * n)
    ty = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    
    # We use tms_y for sqlite queries
    tms_y = (2 ** z) - 1 - ty
    
    mbtiles_path = os.path.join(DATA_DIR, "roads.mbtiles")
    if not os.path.exists(mbtiles_path):
        return web.json_response({"error": "No roads data"}, status=404)
        
    def _find_nearest():
        conn = sqlite3.connect(f"file:{mbtiles_path}?mode=ro", uri=True)
        c = conn.cursor()
        c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (z, tx, tms_y))
        row = c.fetchone()
        conn.close()
        
        if not row or not row[0]:
            return None
            
        data = row[0]
        if data.startswith(b'\x1f\x8b'):
            data = gzip.decompress(data)
            
        decoded = mapbox_vector_tile.decode(data, y_coord_down=True)
        layer = decoded.get('sql_statement')
        if not layer:
            return None
            
        # Convert tile pixel coordinates back to lon/lat
        def px_to_lonlat(px, py):
            tile_size = 4096
            fx = px / tile_size
            fy = py / tile_size
            gx = tx + fx
            gy = ty + fy
            n = 2.0 ** z
            lon_deg = gx / n * 360.0 - 180.0
            lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * gy / n)))
            lat_deg = math.degrees(lat_rad)
            return lon_deg, lat_deg

        lines = []
        for feat in layer.get('features', []):
            geom = feat.get('geometry')
            if not geom:
                continue
            if geom['type'] == 'LineString':
                coords = [px_to_lonlat(p[0], p[1]) for p in geom['coordinates']]
                lines.append(LineString(coords))
            elif geom['type'] == 'MultiLineString':
                for part in geom['coordinates']:
                    coords = [px_to_lonlat(p[0], p[1]) for p in part]
                    lines.append(LineString(coords))
                    
        if not lines:
            return None
            
        target = Point(lon, lat)
        min_dist = float('inf')
        best_pt = None
        
        for line in lines:
            p1, p2 = nearest_points(target, line)
            dist = ((p1.x - p2.x)**2 + (p1.y - p2.y)**2)**0.5
            if dist < min_dist:
                min_dist = dist
                best_pt = p2
                
        # Approx 1 degree = 111km. 10m is ~0.00009 degrees.
        if min_dist < 0.00009 and best_pt:
            return {"lat": best_pt.y, "lon": best_pt.x}
        return None

    import asyncio
    res = await asyncio.to_thread(_find_nearest)
    if res:
        return web.json_response(res, headers={'Access-Control-Allow-Origin': '*'})
    else:
        return web.json_response({"error": "No road found"}, status=404, headers={'Access-Control-Allow-Origin': '*'})

async def static_fallback_handler(request):
    """Serve static assets from DIST_DIR (JS, CSS, fonts etc).
    This is the last route so it does not override any tile routes."""
    filename = request.match_info.get('filename', '')
    file_path = os.path.join(DIST_DIR, filename)
    if os.path.isfile(file_path):
        return web.FileResponse(file_path)
    # SPA fallback: serve index.html for any unknown path
    index_path = os.path.join(DIST_DIR, 'index.html')
    if os.path.exists(index_path):
        headers = {'Cache-Control': 'no-cache, no-store, must-revalidate'}
        return web.FileResponse(index_path, headers=headers)
    return web.Response(status=404)

async def preload_tiles(app):
    def _preload():
        import math
        print("Preloading tiles for center viewport...")
        center_lon, center_lat = 74.255672, 34.525889
        for z in [12, 13, 14]:
            lat_rad = math.radians(center_lat)
            n = 2.0 ** z
            tx = int((center_lon + 180.0) / 360.0 * n)
            ty = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
            for dx in [-1, 0, 1]:
                for dy in [-1, 0, 1]:
                    x, y = tx + dx, ty + dy
                    try:
                        get_elevation_data(z, x, y)
                        get_vector_tile_data('roads', z, x, y)
                        get_vector_tile_data('buildings', z, x, y)
                        get_vector_tile_data('trees', z, x, y)
                    except:
                        pass
        print("Tile preloading complete.")
    import asyncio
    asyncio.create_task(asyncio.to_thread(_preload))

app = web.Application()
app.on_startup.append(preload_tiles)
app.add_routes([
    web.get('/api/shutdown', shutdown_handler),
    web.get('/nearest_road', nearest_road_handler),
    web.get('/viewshed', viewshed_handler),
    web.get('/{layer:roads|buildings|trees}/{z}/{x}/{y}', vector_tile_handler),
    web.get('/elevation/{z}/{x}/{y}', elevation_tile_handler),
    web.get(r'/{file:satellite_[0-9]+_[0-9]+_[0-9]+\.png}', satellite_tile_handler),
    web.get('/contours_tiles/{z}/{x}/{y}', contour_tile_handler),
    web.get('/', index_handler),
    web.get(r'/{filename:.+}', static_fallback_handler),
])

if __name__ == '__main__':
    print(f"Serving local tiles at http://localhost:{PORT}")
    
    def open_browser():
        url = f'http://localhost:{PORT}/'
        try:
            import subprocess
            subprocess.Popen(['start', url], shell=True, creationflags=0x08000000)
        except:
            webbrowser.open(url)
            
    # threading.Timer(0.5, open_browser).start()
    
    try:
        web.run_app(app, port=PORT, print=None)
    except Exception as e:
        with open(os.path.join(DATA_DIR, '..', 'crash.log'), 'w') as f:
            import traceback
            f.write(traceback.format_exc())
