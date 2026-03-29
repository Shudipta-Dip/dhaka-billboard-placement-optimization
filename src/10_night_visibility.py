"""
night_visibility.py
Builds a Night Visibility Index for each pilot segment anchor using two data sources:

1. NASA GIBS WMTS Tiles (VIIRS Black Marble) - satellite nighttime radiance
   - Public tiles, no auth required
   - Returns brightness value (0-255) at each anchor coordinate

2. OSM Late-Night Amenities - POIs open after 9 PM at each anchor
   - Uses proven Overpass API infrastructure
   - Amenity types: restaurant, cafe, fuel, pharmacy, hospital, convenience store

Output: night_visibility.csv
"""
import requests
import json
import csv
import time
import math

try:
    from PIL import Image
    from io import BytesIO
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

OUTPUT_CSV = 'night_visibility.csv'
OVERPASS_URL = 'http://overpass-api.de/api/interpreter'

ANCHORS = [
    ('Azampur -> Airport',       'Azampur Bus Stand',             23.8773, 90.3884),
    ('Airport -> Kuril',         'Airport Overbridge',            23.8527, 90.4002),
    ('Kuril -> Badda',           'Kuril Bishwa Road',             23.8265, 90.4200),
    ('Badda -> Rampura',         'Badda Link Road',               23.7790, 90.4281),
    ('Rampura -> Malibag',       'Rampura Bridge / BTV Office',   23.7553, 90.4228),
    ('Malibag -> Shantinagar',   'Malibag Rail Gate',             23.7413, 90.4175),
    ('Shantinagar -> Gulisthan', 'Shantinagar Mor',               23.7318, 90.4142),
    ('(Terminal)',               'Gulisthan',                     23.7261, 90.4082),
]

LATE_NIGHT_POI_TYPES = [
    'restaurant', 'cafe', 'fast_food', 'bar', 'nightclub',
    'fuel', 'pharmacy', 'hospital', 'clinic',
    'convenience', 'supermarket', 'marketplace',
    'bank', 'atm',
]

# ─── PART 1: NASA VIIRS GIBS TILE ─────────────────────────────────────────────
def latlon_to_tile(lat, lon, zoom):
    """Convert lat/lon to WMTS tile coordinates for EPSG:4326."""
    n = 2 ** zoom
    tile_x = int((lon + 180.0) / 360.0 * n)
    tile_y = int((90.0 - lat) / 180.0 * n)
    return tile_x, tile_y

def pixel_in_tile(lat, lon, zoom, tile_size=256):
    """Get the pixel offset within the tile."""
    n = 2 ** zoom
    x_frac = (lon + 180.0) / 360.0 * n
    y_frac = (90.0 - lat) / 180.0 * n
    px = int((x_frac - math.floor(x_frac)) * tile_size)
    py = int((y_frac - math.floor(y_frac)) * tile_size)
    return px, py

def get_nasa_brightness(lat, lon):
    """
    Fetch VIIRS Black Marble tile from NASA GIBS and read pixel brightness.
    Uses the VNP46 monthly product (latest available month).
    """
    if not PIL_AVAILABLE:
        return None, "PIL not installed"

    zoom = 7
    tx, ty = latlon_to_tile(lat, lon, zoom)
    px, py = pixel_in_tile(lat, lon, zoom)

    # NASA GIBS WMTS - VIIRS Day/Night Band At-Sensor Radiance (500m, EPSG:4326)
    # Format: /date/resolution/zoom/row/col.png  (date = YYYY-MM-DD)
    url = (
        f"https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/"
        f"VIIRS_SNPP_DayNightBand_At_Sensor_Radiance/default/2024-10-01/"
        f"500m/{zoom}/{ty}/{tx}.png"
    )
    try:
        resp = requests.get(url, timeout=20,
                           headers={'User-Agent': 'Mozilla/5.0'})
        if resp.status_code == 200:
            img = Image.open(BytesIO(resp.content)).convert('L')  # Grayscale
            brightness = img.getpixel((px, py))
            return brightness, url
        elif resp.status_code == 404:
            return 0, f"Tile not found (dark area / no data)"
        else:
            return None, f"HTTP {resp.status_code}"
    except Exception as e:
        return None, str(e)

# ─── PART 2: OSM LATE-NIGHT AMENITIES ─────────────────────────────────────────
def query_late_night_pois(lat, lng, radius=300):
    """Query OSM for amenities open late or 24/7 near an anchor."""
    # Build union of all late-night amenity types
    union_parts = '\n'.join([
        f'  node["amenity"="{t}"](around:{radius},{lat},{lng});'
        for t in LATE_NIGHT_POI_TYPES
    ])
    # Also look for 24/7 tagged nodes of any type
    union_parts += f'\n  node["opening_hours"~"24/7|22:00|23:00"](around:{radius},{lat},{lng});'
    union_parts += f'\n  node["highway"="street_lamp"](around:{radius},{lat},{lng});'

    query = f"""
[out:json][timeout:30];
(
{union_parts}
);
out tags;
"""
    try:
        resp = requests.post(OVERPASS_URL, data={'data': query}, timeout=40)
        if resp.status_code == 200:
            data = resp.json()
            elements = data.get('elements', [])

            late_night_count = 0
            street_lamp_count = 0
            twenty_four_seven = 0
            poi_names = []

            for el in elements:
                tags = el.get('tags', {})
                if tags.get('highway') == 'street_lamp':
                    street_lamp_count += 1
                else:
                    oh = tags.get('opening_hours', '')
                    if '24/7' in oh:
                        twenty_four_seven += 1
                    late_night_count += 1
                    name = tags.get('name', tags.get('amenity', ''))
                    if name:
                        poi_names.append(name)

            return {
                'late_night_pois': late_night_count,
                'street_lamps_osm': street_lamp_count,
                'open_24_7': twenty_four_seven,
                'poi_examples': '; '.join(poi_names[:5]),
                'status': 'ok'
            }
        else:
            return {'late_night_pois': 0, 'street_lamps_osm': 0,
                    'open_24_7': 0, 'poi_examples': '', 'status': f'HTTP {resp.status_code}'}
    except Exception as e:
        return {'late_night_pois': 0, 'street_lamps_osm': 0,
                'open_24_7': 0, 'poi_examples': '', 'status': str(e)}

# ─── MAIN ─────────────────────────────────────────────────────────────────────
def main():
    print("\n" + "="*70)
    print("  NIGHT VISIBILITY INDEX")
    print(f"  PIL Available: {PIL_AVAILABLE}")
    print("="*70 + "\n")

    results = []

    for seg_name, local_name, lat, lng in ANCHORS:
        print(f"[{local_name}]")

        # NASA brightness
        if PIL_AVAILABLE:
            print("  Fetching NASA VIIRS tile...")
            brightness, detail = get_nasa_brightness(lat, lng)
            print(f"  NASA Brightness: {brightness} | {detail}")
        else:
            brightness = None
            print("  Skipping NASA (PIL not installed)")
        time.sleep(1)

        # OSM late-night POIs
        print("  Querying OSM late-night amenities...")
        osm = query_late_night_pois(lat, lng)
        print(f"  Late-Night POIs: {osm['late_night_pois']} | 24/7: {osm['open_24_7']} | Lamps: {osm['street_lamps_osm']}")
        if osm['poi_examples']:
            safe = osm['poi_examples'].encode('ascii', errors='replace').decode('ascii')
            print(f"  Examples: {safe}")
        print()

        results.append({
            'segment_name': seg_name,
            'anchor_name': local_name,
            'lat': lat,
            'lng': lng,
            'nasa_viirs_brightness': brightness if brightness is not None else 'N/A',
            'late_night_pois_osm': osm['late_night_pois'],
            'open_24_7_count': osm['open_24_7'],
            'street_lamps_osm': osm['street_lamps_osm'],
            'poi_examples': osm['poi_examples'],
            'osm_status': osm['status'],
        })
        time.sleep(4)

    # Write CSV
    fieldnames = ['segment_name', 'anchor_name', 'lat', 'lng',
                  'nasa_viirs_brightness', 'late_night_pois_osm',
                  'open_24_7_count', 'street_lamps_osm', 'poi_examples', 'osm_status']
    with open(OUTPUT_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    # Summary
    print("="*70)
    print("  NIGHT VISIBILITY SUMMARY")
    print(f"  {'Segment':<30} | {'NASA':>6} | {'POIs':>5} | {'24/7':>4} | {'Lamps':>5}")
    print("-"*70)
    for r in results:
        print(f"  {r['segment_name']:<30} | {str(r['nasa_viirs_brightness']):>6} | {r['late_night_pois_osm']:>5} | {r['open_24_7_count']:>4} | {r['street_lamps_osm']:>5}")

    print(f"\n  Written to: {OUTPUT_CSV}")
    print("="*70 + "\n")

if __name__ == '__main__':
    main()
