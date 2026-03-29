"""
Q3: Peak Hour Algorithm
Filters the raw 9,408 dataset into Morning and Evening peak windows,
recalculates the Internal Proxy (mins/km), generates a tailored CVI, 
and runs the Billboard Optimization independently for both windows.
"""
import csv
import sys
import itertools
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE_CSV = 'pilot_traffic_data_extended.csv'
POI_CSV = 'poi_density.csv'

MORNING_SLOTS = ['7:30 AM', '8:00 AM', '8:30 AM', '9:00 AM', '9:30 AM', '10:00 AM', '10:30 AM']
EVENING_SLOTS = ['4:30 PM', '5:00 PM', '5:30 PM', '6:00 PM', '6:30 PM', '7:00 PM', '7:30 PM', '8:00 PM', '8:30 PM']

def load_poi_scores():
    scores = {}
    with open(POI_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            sid = int(row['segment_id'])
            scores[sid] = float(row['normalized_poi_score'])
    return scores

def calculate_peak_scenario(scenario_name, target_slots, poi_scores):
    print(f"\n{'='*70}")
    print(f"  SCENARIO: {scenario_name.upper()} PEAK ({target_slots[0]} - {target_slots[-1]})")
    print(f"{'='*70}")
    
    # 1. Calculate Internal Proxy for Base Segments (1-7) only during these slots
    seg_totals = defaultdict(lambda: {'total_mins_km': 0.0, 'count': 0, 'name': ''})
    
    with open(BASE_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['time_slot'] not in target_slots:
                continue
            
            sid_str = row['segment_id']
            # We ONLY want to average the base 7 segments to build the CVI nodes
            if len(sid_str) > 1: # 1, 2, ..., 7. But derivations are like "1, 2, 3"
                continue 
                
            sid = int(sid_str)
            seg_totals[sid]['total_mins_km'] += float(row['mins_per_km'])
            seg_totals[sid]['count'] += 1
            if not seg_totals[sid]['name']:
                seg_totals[sid]['name'] = row['segment_name']
                
    # Normalize Internal
    internal_scores = {}
    
    # Check if empty (shouldn't be)
    if not seg_totals:
        print("No matching time slots found.")
        return
        
    avg_map = {sid: (data['total_mins_km'] / data['count']) for sid, data in seg_totals.items()}
    max_rate = max(avg_map.values())
    
    for sid, avg in avg_map.items():
        internal_scores[sid] = avg / max_rate
        
    # 2. Build CVI per segment (50/50)
    cvi_results = {}
    print("\n  [CVI Baseline Ratings]")
    for sid in range(1, 8):
        int_s = internal_scores[sid]
        ext_s = poi_scores[sid]
        cvi = (int_s * 0.50) + (ext_s * 0.50)
        cvi_results[sid] = cvi
        print(f"    Seg {sid} | CVI: {cvi:.3f} | [Int: {int_s:.3f}, Ext: {ext_s:.3f}] - {seg_totals[sid]['name']}")
        
    # 3. Simulate Reach for 28 Routes
    routes = []
    for i in range(1, 8):
        for j in range(i, 8):
            path = list(range(i, j + 1))
            pvw = sum([cvi_results[seg_id] for seg_id in path])
            routes.append({'path': path, 'pvw': pvw})
            
    total_volume_weight = sum([r['pvw'] for r in routes])
    target_reach = 0.80 * total_volume_weight
    
    print(f"\n  [Optimization Engine]")
    print(f"    Total Passenger Weight: {total_volume_weight:.2f}")
    print(f"    80% Checkpoint: {target_reach:.2f}\n")
    
    # Optimization Loop
    segments_pool = [1, 2, 3, 4, 5, 6, 7]
    for num_boards in range(1, 8):
        best_reach = 0
        best_combo = None
        
        for test_combo in itertools.combinations(segments_pool, num_boards):
            covered_volume = 0
            for r in routes:
                if any(board in r['path'] for board in test_combo):
                    covered_volume += r['pvw']
                    
            if covered_volume > best_reach:
                best_reach = covered_volume
                best_combo = test_combo
                
        pct_reach = (best_reach / total_volume_weight) * 100
        print(f"    {num_boards} Billboard(s) at {best_combo} -> Reach: {best_reach:.2f} ({pct_reach:.1f}%)")
        
        if best_reach >= target_reach:
            print(f"\n  ✅ REACH TARGET SECURED: {num_boards} placements optimally cover the {scenario_name} rush.")
            break

def main():
    poi_scores = load_poi_scores()
    calculate_peak_scenario("Morning", MORNING_SLOTS, poi_scores)
    calculate_peak_scenario("Evening", EVENING_SLOTS, poi_scores)

if __name__ == '__main__':
    main()
