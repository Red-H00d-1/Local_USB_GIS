import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
import mercantile

DIRECTORY = r"C:\Users\ranhv\PROJECT\GISV2\NEW GIS DATA"
SATELLITE_DIR = os.path.join(DIRECTORY, "visual_tiles")

# Bounding boxes
BBOX_REGIONAL = [65.0, 24.0, 85.0, 40.0]  # Z5-Z7 (Pakistan/Northern India)
BBOX_KASHMIR = [72.30, 32.10, 80.40, 37.15]  # Z8-Z9 (Kashmir detailed focus)

ESRI_URL_TEMPLATE = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def download_tile(z, x, y):
    filename = f"satellite_{z}_{x}_{y}.png"
    filepath = os.path.join(SATELLITE_DIR, filename)
    
    if os.path.exists(filepath):
        return True, filename
        
    url = ESRI_URL_TEMPLATE.format(z=z, y=y, x=x)
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (TacticalGIS/1.0)'})
    
    try:
        res = urllib.request.urlopen(req, timeout=10)
        data = res.read()
        with open(filepath, 'wb') as f:
            f.write(data)
        return True, filename
    except Exception as e:
        if "404" in str(e) or "Not Found" in str(e):
            return False, filename
        print(f"Error downloading {filename}: {e}")
        time.sleep(1) # Backoff
        return False, filename

def main():
    ensure_dir(SATELLITE_DIR)
    
    tiles_to_download = []
    # Fetch regional macro (Z5-Z7)
    for z in range(5, 8):
        tiles_to_download.extend(list(mercantile.tiles(BBOX_REGIONAL[0], BBOX_REGIONAL[1], BBOX_REGIONAL[2], BBOX_REGIONAL[3], z)))
    
    # Fetch detailed macro (Z8-Z9)
    for z in range(8, 10):
        tiles_to_download.extend(list(mercantile.tiles(BBOX_KASHMIR[0], BBOX_KASHMIR[1], BBOX_KASHMIR[2], BBOX_KASHMIR[3], z)))
        
    print(f"Total macro tiles to download: {len(tiles_to_download)}")
    
    downloaded = 0
    failed = 0
    
    with ThreadPoolExecutor(max_workers=16) as executor:
        futures = {executor.submit(download_tile, t.z, t.x, t.y): t for t in tiles_to_download}
        
        for future in as_completed(futures):
            success, filename = future.result()
            if success:
                downloaded += 1
            else:
                failed += 1
                
    print(f"Completed downloading {downloaded} macro satellite tiles. Failed/Skipped: {failed}")

if __name__ == "__main__":
    main()
