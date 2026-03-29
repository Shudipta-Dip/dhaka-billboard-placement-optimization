"""
Q2: Composite Volume Index Algorithm
Merges Internal (Mins/Km) and External (OSM POI) proxies to calculate
the true passenger volume per segment.
Then runs the Set Cover simulation to answer Billboard Coverage > 80%.
"""
import sys
import csv
import itertools

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

INTERNAL_CSV = 'internal_proxy.csv'
EXTERNAL_CSV = 'poi_density.csv'
OUT_CSV = 'composite_volume_index.csv'

# Configurable Weights for the Proxy (Must sum to 1.0)
WEIGHT_INTERNAL = 0.50
WEIGHT_EXTERNAL = 0.50

def load_proxy_scores():
    scores = {}
    
    # Load Internal
    with open(INTERNAL_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = int(row['segment_id'])
            scores[sid] = {
                'name': row['segment_name'],
                'internal_score': float(row['internal_volume_score'])
            }
            
    # Load External
    with open(EXTERNAL_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = int(row['segment_id'])
            if sid in scores:
                scores[sid]['external_score'] = float(row['normalized_poi_score'])
                
    return scores

def main():
    print("="*60)
    print("  COMPOSITE VOLUME INDEX & REACH SIMULATION")
    print("="*60)
    
    scores = load_proxy_scores()
    
    # Calculate CVI
    print(f"\n[1] Merging Proxies (Internal: {WEIGHT_INTERNAL*100}%, External: {WEIGHT_EXTERNAL*100}%)")
    cvi_results = []
    
    for sid in range(1, 8):
        s = scores[sid]
        int_s = s['internal_score']
        ext_s = s['external_score']
        
        cvi = (int_s * WEIGHT_INTERNAL) + (ext_s * WEIGHT_EXTERNAL)
        cvi_results.append({
            'segment_id': sid,
            'name': s['name'],
            'internal': int_s,
            'external': ext_s,
            'cvi': round(cvi, 3)
        })
        print(f"  Seg {sid} | CVI {round(cvi,3):.3f} (Int: {int_s}, Ext: {ext_s})")
        
    # Write to CSV
    with open(OUT_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=['segment_id', 'name', 'internal', 'external', 'cvi'])
        writer.writeheader()
        writer.writerows(cvi_results)
        
    print(f"\n  ✅ Saved CVI dataset to {OUT_CSV}")
    
    # ---------------------------------------------------------
    # PART 2: THE REACH SIMULATION (SET COVER)
    # ---------------------------------------------------------
    print("\n[2] Running Billboard Reach Simulation for > 80% Passenger Volume")
    
    # Generate all 28 O-D routes
    routes = []
    for i in range(1, 8):
        for j in range(i, 8):
            path = list(range(i, j + 1))
            
            # The Passenger Volume Weight (PVW) of the route is defined as the 
            # sum of the CVI of its constituent segments (more dense nodes driven through = more passengers)
            pvw = sum([next(r['cvi'] for r in cvi_results if r['segment_id'] == seg_id) for seg_id in path])
            
            routes.append({
                'path': path,
                'pvw': pvw
            })
            
    total_volume_weight = sum([r['pvw'] for r in routes])
    target_reach = 0.80 * total_volume_weight
    
    print(f"  Total Passenger Volume Weight (All 28 routes): {total_volume_weight:.2f}")
    print(f"  Target 80% Reach Threshold: {target_reach:.2f}\n")
    
    # Check best structural placement
    segments_pool = [1, 2, 3, 4, 5, 6, 7]
    for num_boards in range(1, 8):
        best_reach = 0
        best_combo = None
        
        for test_combo in itertools.combinations(segments_pool, num_boards):
            # Calculate total volume covered by these boards
            covered_volume = 0
            for r in routes:
                if any(board in r['path'] for board in test_combo):
                    covered_volume += r['pvw']
                    
            if covered_volume > best_reach:
                best_reach = covered_volume
                best_combo = test_combo
                
        pct_reach = (best_reach / total_volume_weight) * 100
        print(f"  With {num_boards} billboard(s) (Locations: {best_combo}):")
        print(f"    Reach: {best_reach:.2f}/{total_volume_weight:.2f} ({pct_reach:.1f}% of Passenger Volume)\n")
        
        if best_reach >= target_reach:
            print(f"✅ TARGET REACHED: We need {num_boards} strategic billboards to hit 80% Passenger Reach.")
            break

if __name__ == '__main__':
    main()
