"""
Extract High-Traffic POIs from OpenStreetMap using Overpass API.
Calculates an external traffic volume proxy for the 7 segments.
"""
import requests
import time
import csv
import sys
import math

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# 8 Anchor points defining the 7 segments
# We strictly define their coordinates to avoid Nominatim geocoding failures
ANCHORS = [
    {"name": "Azampur",     "lat": 23.8647, "lon": 90.4000},
    {"name": "Airport",     "lat": 23.8516, "lon": 90.4077},
    {"name": "Kuril",       "lat": 23.8219, "lon": 90.4223},
    {"name": "Badda",       "lat": 23.7853, "lon": 90.4268},
    {"name": "Rampura",     "lat": 23.7628, "lon": 90.4208},
    {"name": "Malibag",     "lat": 23.7485, "lon": 90.4145},
    {"name": "Shantinagar", "lat": 23.7388, "lon": 90.4128},
    {"name": "Gulisthan",   "lat": 23.7250, "lon": 90.4111}
]

# High-traffic POI tags to extract
# We look for nodes/ways that match these specific high-footfall tags
OVERPASS_URL = "http://overpass-api.de/api/interpreter"
RADIUS_METERS = 800  # 800m radius covers the road corridor nicely

def get_midpoint(lat1, lon1, lat2, lon2):
    return (lat1 + lat2) / 2.0, (lon1 + lon2) / 2.0

def get_poi_count(lat, lon, r):
    """Hits the Overpass API for major POIs within radius r around lat,lon."""
    query = f"""
    [out:json][timeout:25];
    (
      node["amenity"~"school|university|college|hospital|clinic|marketplace|bus_station|bank"](around:{r},{lat},{lon});
      way["amenity"~"school|university|college|hospital|clinic|marketplace|bus_station|bank"](around:{r},{lat},{lon});
      node["building"="commercial"](around:{r},{lat},{lon});
      way["building"="commercial"](around:{r},{lat},{lon});
      node["shop"~"mall|supermarket|department_store|wholesale|clothes|electronics"](around:{r},{lat},{lon});
      way["shop"~"mall|supermarket|department_store|wholesale|clothes|electronics"](around:{r},{lat},{lon});
    );
    out count;
    """
    
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://z.overpass-api.de/api/interpreter"
    ]
    
    for attempt in range(3):
        for ep in endpoints:
            try:
                response = requests.post(ep, data={'data': query}, timeout=30)
                if response.status_code == 200:
                    data = response.json()
                    total = 0
                    if 'elements' in data and len(data['elements']) > 0:
                        counts = data['elements'][0].get('tags', {})
                        total += int(counts.get('nodes', 0))
                        total += int(counts.get('ways', 0))
                        total += int(counts.get('relations', 0))
                    return total
                elif response.status_code == 429:
                    print(f"\n      [Rate Limited by {ep}], waiting 10s...")
                    time.sleep(10)
                else:
                    print(f"\n      [Error {response.status_code} from {ep}]: {response.text[:100]}")
            except Exception as ex:
                print(f"\n      [Timeout/Exception from {ep}]: {ex}")
        print(f"      Retrying attempt {attempt+1}/3 after 5s sleep...")
        time.sleep(5)
        
    return 0

def main():
    print("="*60)
    print("  EXTRACTING OPENSTREETMAP POI DENSITY (EXTERNAL PROXY)")
    print("="*60)
    
    # Decouple the calls: we have 8 distinct anchors. We query them individually first.
    anchor_scores = {}
    for idx, anchor in enumerate(ANCHORS):
        print(f"  [1/2] Geocoding Anchor {idx+1}/8: {anchor['name']} (300m radius)...", flush=True)
        count = get_poi_count(anchor['lat'], anchor['lon'], 300)
        anchor_scores[anchor['name']] = count
        print(f"        -> Found {count} major POIs.")
        time.sleep(2) # rate limit safety
        
    print("\n  [2/2] Combining Anchor Data into Route Segments...")
    results = []
    
    for i in range(7):
        origin = ANCHORS[i]
        dest = ANCHORS[i+1]
        
        segment_id = str(i + 1)  
        seg_name = f"{origin['name']} -> {dest['name']}"
        
        # Segment density is simply the sum of origin + dest anchor POIs
        count_origin = anchor_scores[origin['name']]
        count_dest = anchor_scores[dest['name']]
        total_count = count_origin + count_dest
        
        results.append({
            'segment_id': segment_id,
            'segment_name': seg_name,
            'poi_count': total_count
        })
        
    print(f"\n  Normalizing POI counts using Max-Scaling (x / max) ...")
    max_pois = max(r['poi_count'] for r in results) if results else 1
    if max_pois == 0:
        max_pois = 1
        
    for r in results:
        normalized = r['poi_count'] / max_pois
        r['normalized_poi_score'] = round(normalized, 3)
        print(f"    Segment {r['segment_id']:2s} POI Score: {r['normalized_poi_score']} ({r['poi_count']} absolute)")

    csv_out = 'poi_density.csv'
    with open(csv_out, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['segment_id', 'segment_name', 'poi_count', 'normalized_poi_score'])
        writer.writeheader()
        writer.writerows(results)
    print(f"\n✅ Data saved to {csv_out}")

if __name__ == '__main__':
    main()
