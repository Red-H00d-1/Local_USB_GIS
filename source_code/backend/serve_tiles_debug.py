import sys
try:
    import http.server
    import socketserver
    import urllib.parse
    import os
    import io
    import rasterio
    import numpy as np
    from PIL import Image
    from functools import lru_cache
    import json
    import mapbox_vector_tile
    from skimage import measure
    
    import sqlite3
    import viewshed
    import sys
    import gzip
    import webbrowser
    import threading
    
    if getattr(sys, 'frozen', False):
        # Running as compiled bundle
        DIST_DIR = os.path.join(sys._MEIPASS, 'dist')
        # The executable is in USB_DEPLOY, so data is right next to it:
        EXE_DIR = os.path.dirname(sys.executable)
        DATA_DIR = os.path.abspath(os.path.join(EXE_DIR, 'NEW GIS DATA'))
        
        # Redirect stdout and stderr to prevent crash in windowless mode
        class DummyWriter:
            def write(self, *args, **kwargs): pass
            def flush(self, *args, **kwargs): pass
            def isatty(self): return False
        sys.stdout = DummyWriter()
        sys.stderr = DummyWriter()
    else:
        # Running from python script
        BASE_DIR = os.path.dirname(os.path.abspath(__file__))
        DIST_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'frontend', 'dist'))
        DATA_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'NEW GIS DATA'))
    
    PORT = 8080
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
                    
                    # The raw GeoTIFF is 512x512, but MapLibre expects 256x256
                    # We MUST resize it to 256x256, otherwise the terrain grid is completely broken
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.NEAREST)
                        
                    return img
            else:
                # 0m flat tile (if data is missing)
                # v = 0 + 32768 = 32768 -> R=128, G=0, B=0
                rgb = np.full((256, 256, 3), [128, 0, 0], dtype=np.uint8)
                return Image.fromarray(rgb, 'RGB')
        else:
            # Fetch pre-generated tile from SQLite MBTiles cache (Proper Cache Management)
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
                
            # Fallback: dynamically generate the missing tile from Z=14
            return generate_tile(z, x, y)
    
    def generate_tile(z, x, y):
        if z >= 14:
            return get_elevation_tile(14, x, y)
        
        if z < 11:
            # Prevent extreme recursion depth for low zoom levels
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
    
    class TileRequestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=DIST_DIR, **kwargs)
    
        def log_message(self, format, *args):
            # Suppress all logging to prevent crashes in windowless mode where sys.stderr is None
            pass
    
        def do_GET(self):
            parsed_path = urllib.parse.urlparse(self.path)
            path = parsed_path.path
            
            if path == '/api/shutdown':
                self.send_response(200)
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(b"Shutting down")
                # Run shutdown in a separate thread so this request can finish
                threading.Thread(target=lambda: os._exit(0)).start()
                return
    
            if path == '/viewshed':
                query = urllib.parse.parse_qs(parsed_path.query)
                try:
                    lat = float(query.get('lat', [0])[0])
                    lon = float(query.get('lon', [0])[0])
                    radius = float(query.get('radius', [5000])[0])
                    observer_height = float(query.get('observer_height', [1.8])[0])
                    target_height = float(query.get('target_height', [0.0])[0])
                    
                    result = viewshed.calculate_viewshed(lat, lon, radius_m=radius, observer_height=observer_height, target_height=target_height)
                    response_data = json.dumps(result).encode('utf-8')
                    self.send_response(200)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(response_data)))
                    self.end_headers()
                    self.wfile.write(response_data)
                except Exception as e:
                    self.send_response(500)
                    self.end_headers()
                    self.wfile.write(str(e).encode('utf-8'))
                return
    
            # Handle Vector MBTiles
            if (path.startswith('/roads/') or 
                path.startswith('/buildings/') or 
                path.startswith('/trees/')) and '.pbf' in path:
                
                parts = path.strip('/').split('/')
                if len(parts) == 4:
                    layer_name = parts[0] # roads, buildings, trees
                    z = int(parts[1])
                    x = int(parts[2])
                    y = int(parts[3].split('?')[0].replace('.pbf', ''))
                    
                    mbtiles_file = os.path.join(DATA_DIR, f"{layer_name}.mbtiles")
                    
                    if os.path.exists(mbtiles_file):
                        try:
                            conn = sqlite3.connect(mbtiles_file)
                            c = conn.cursor()
                            # MBTiles uses TMS y coordinates
                            tms_y = (2 ** z) - 1 - y
                            c.execute("SELECT tile_data FROM tiles WHERE zoom_level=? AND tile_column=? AND tile_row=?", (z, x, tms_y))
                            row = c.fetchone()
                            conn.close()
                            
                            if row and row[0]:
                                data = row[0]
                                if data.startswith(b'\x1f\x8b'):
                                    data = gzip.decompress(data)
                                
                                if layer_name == 'trees':
                                    import mapbox_vector_tile
                                    decoded = mapbox_vector_tile.decode(data)
                                    if 'trees' in decoded:
                                        layer = decoded['trees']
                                        layer['name'] = 'trees'
                                        for f in layer['features']:
                                            geom = f['geometry']
                                            if geom['type'] == 'Point':
                                                x, y = geom['coordinates']
                                                size = 8
                                                f['geometry'] = {
                                                    'type': 'Polygon',
                                                    'coordinates': [[[x-size, y-size], [x+size, y-size], [x+size, y+size], [x-size, y+size], [x-size, y-size]]]
                                                }
                                        data = mapbox_vector_tile.encode([layer])
    
                                self.send_response(200)
                                self.send_header('Access-Control-Allow-Origin', '*')
                                self.send_header('Content-type', 'application/x-protobuf')
                                self.send_header('Content-Length', str(len(data)))
                                self.end_headers()
                                self.wfile.write(data)
                                return
                        except Exception as e:
                            print(f"Error serving MBTiles vector {path}: {e}")
                    
                    # Return 204 No Content if tile not found, this prevents MapLibre from crashing when parsing empty b""
                    self.send_response(204)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.end_headers()
                    return
                
            if path.startswith('/elevation/') and path.endswith('.png'):
                parts = path.strip('/').split('/')
                if len(parts) == 4:
                    try:
                        z = int(parts[1])
                        x = int(parts[2])
                        y = int(parts[3].split('.')[0])
                        
                        if z <= 14:
                            img = get_elevation_tile(z, x, y)
                            img_byte_arr = io.BytesIO()
                            img.save(img_byte_arr, format='PNG')
                            img_bytes = img_byte_arr.getvalue()
                            
                            self.send_response(200)
                            self.send_header('Access-Control-Allow-Origin', '*')
                            self.send_header('Content-type', 'image/png')
                            self.send_header('Content-Length', str(len(img_bytes)))
                            self.end_headers()
                            self.wfile.write(img_bytes)
                            return
                        else:
                            # Return 4500m flat tile for overzoom if MapLibre ever asks (it shouldn't if maxzoom=14)
                            pass
                    except Exception as e:
                        print(f"Error serving elevation tile: {e}")
                        pass
                            
            elif path.startswith('/satellite_') and path.endswith('.png'):
                # Serve the static visual tiles directly from NEW GIS DATA/visual_tiles
                png_filename = path.strip('/')
                png_path = os.path.join(DATA_DIR, "visual_tiles", png_filename)
                    
                if os.path.exists(png_path):
                    with open(png_path, 'rb') as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('Content-type', 'image/png')
                    self.send_header('Content-Length', str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
            elif path.startswith('/contours_tiles/') and path.endswith('.pbf'):
                # Serve dynamic on-the-fly Mapbox Vector Tiles for contours!
                parts = path.strip('/').split('/')
                if len(parts) == 4:
                    z, x, y_ext = parts[1], parts[2], parts[3]
                    y = int(y_ext.split('.')[0])
                    z, x = int(z), int(x)
                    
                    # We currently only support Z14 natively, MapLibre will overzoom automatically
                    if z == 14:
                        raw_elev = get_raw_elevation(z, x, y)
                        if raw_elev is not None:
                            height, width = raw_elev.shape
                            valid_mask = ~np.isnan(raw_elev)
                            if np.any(valid_mask):
                                min_elev = int(np.floor(np.nanmin(raw_elev) / 10) * 10)
                                max_elev = int(np.ceil(np.nanmax(raw_elev) / 10) * 10)
                                
                                features = []
                                for level in range(min_elev, max_elev + 10, 10):
                                    contours = measure.find_contours(raw_elev, level)
                                    for contour in contours:
                                        # MVT uses Mapbox vector coordinates (0-4096 by default)
                                        pts = []
                                        for point in contour:
                                            r, c = point
                                            mvt_x = int(c * (4096.0 / width))
                                            mvt_y = int(r * (4096.0 / height))
                                            pts.append(f"{mvt_x} {mvt_y}")
                                        
                                        if len(pts) >= 2:
                                            wkt = "LINESTRING (" + ", ".join(pts) + ")"
                                            features.append({
                                                "geometry": wkt,
                                                "properties": {"elev": level}
                                            })
                                
                                if len(features) > 0:
                                    layer = {
                                        "name": "contours",
                                        "features": features
                                    }
                                    pbf = mapbox_vector_tile.encode([layer], y_coord_down=True)
                                    
                                    self.send_response(200)
                                    self.send_header('Access-Control-Allow-Origin', '*')
                                    self.send_header('Content-type', 'application/x-protobuf')
                                    self.send_header('Content-Length', str(len(pbf)))
                                    self.end_headers()
                                    self.wfile.write(pbf)
                                    return
                    
                    # Return empty PBF if no features or z != 14
                    self.send_response(200)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('Content-type', 'application/x-protobuf')
                    self.send_header('Content-Length', "0")
                    self.end_headers()
                    self.wfile.write(b"")
                    return
            
            # If it doesn't match our API routes, let SimpleHTTPRequestHandler handle it (e.g., serving dist/index.html)
            return super().do_GET()
    
    class ThreadingSimpleServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
        request_queue_size = 100
        pass
    
    try:
        with ThreadingSimpleServer(("", PORT), TileRequestHandler) as httpd:
            print(f"Serving local tiles at http://localhost:{PORT}")
            
            # Auto-open browser
            def open_browser():
                import subprocess
                url = f'http://localhost:{PORT}/'
                try:
                    subprocess.Popen(['start', url], shell=True, creationflags=0x08000000)
                except:
                    webbrowser.open(url)
            
            threading.Timer(0.5, open_browser).start()
            
            httpd.serve_forever()
    except Exception as e:
        with open(os.path.join(DATA_DIR, '..', 'crash.log'), 'w') as f:
            import traceback
            f.write(traceback.format_exc())
    

except Exception as e:
    import traceback
    with open('E:/crash.log', 'w') as f:
        f.write(traceback.format_exc())
