"""
Script to derive remaining sub-segment data by subtracting split data from the main baseline.
Outputs the combined final zones into a new separate CSV file, preserving the original.
"""
import csv

MAIN_CSV = 'pilot_traffic_data.csv'
SPLIT_CSV = 'pilot_traffic_data_split.csv'
FINAL_CSV = 'pilot_traffic_data_final.csv'

CSV_HEADERS = [
    "segment_id", "segment_name", "day_of_week", "time_slot",
    "typical_min_minutes", "typical_max_minutes",
    "route_name", "distance_km", "ses_weight", "scraped_at"
]

def load_csv(filename):
    data = []
    try:
        with open(filename, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                data.append(row)
    except FileNotFoundError:
        print(f"Warning: {filename} not found.")
    return data

def main():
    print("Loading datasets...")
    main_data = load_csv(MAIN_CSV)
    split_data = load_csv(SPLIT_CSV)
    
    # Map index for quick O(1) lookups
    # Key: (Segment_ID, Day, Time)
    main_map = {(r['segment_id'], r['day_of_week'], r['time_slot']): r for r in main_data}
    split_map = {(r['segment_id'], r['day_of_week'], r['time_slot']): r for r in split_data}
    
    # Track the final rows
    final_rows = []
    
    # Generate the derived rows for 1b and 3b by looking up the matches
    print("Deriving segmented data...")
    days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    times = []
    for h in range(24):
        for m in [0, 30]:
            period = "AM" if h < 12 else "PM"
            dh = h if h <= 12 else h - 12
            if dh == 0: dh = 12
            times.append(f"{dh}:{m:02d} {period}")
            
    for d in days:
        for t in times:
            # ------- SEGMENT 1 LOGIC -------
            # 1: Uttara -> Kuril
            # 1a: Azampur -> Airport
            # Derived 1b: Airport -> Kuril = 1 - 1a
            if ('1', d, t) in main_map and ('1a', d, t) in split_map:
                r1 = main_map[('1', d, t)]
                r1a = split_map[('1a', d, t)]
                
                # Derive 1b
                r1b = r1.copy()
                r1b['segment_id'] = '1b'
                r1b['segment_name'] = 'Airport -> Kuril'
                r1b['route_name'] = 'Derived Sub-Segment'
                r1b['distance_km'] = str(max(round(float(r1['distance_km']) - float(r1a['distance_km']), 2), 0.0)) if r1['distance_km'] and r1a['distance_km'] else ''
                
                val_1_min = int(r1['typical_min_minutes']) if r1['typical_min_minutes'] else 0
                val_1a_min = int(r1a['typical_min_minutes']) if r1a['typical_min_minutes'] else 0
                r1b['typical_min_minutes'] = str(max((val_1_min - val_1a_min), 0))
                
                val_1_max = int(r1['typical_max_minutes']) if r1['typical_max_minutes'] else 0
                val_1a_max = int(r1a['typical_max_minutes']) if r1a['typical_max_minutes'] else 0
                r1b['typical_max_minutes'] = str(max((val_1_max - val_1a_max), 0))
                
                final_rows.append(r1a)
                final_rows.append(r1b)
            
            # ------- SEGMENT 3 LOGIC -------
            # 3: Badda -> Malibag
            # 3a: Badda -> Rampura
            # Derived 3b: Rampura -> Malibag = 3 - 3a
            if ('3', d, t) in main_map and ('3a', d, t) in split_map:
                r3 = main_map[('3', d, t)]
                r3a = split_map[('3a', d, t)]
                
                # Derive 3b
                r3b = r3.copy()
                r3b['segment_id'] = '3b'
                r3b['segment_name'] = 'Rampura -> Malibag'
                r3b['route_name'] = 'Derived Sub-Segment'
                r3b['distance_km'] = str(max(round(float(r3['distance_km']) - float(r3a['distance_km']), 2), 0.0)) if r3['distance_km'] and r3a['distance_km'] else ''
                
                val_3_min = int(r3['typical_min_minutes']) if r3['typical_min_minutes'] else 0
                val_3a_min = int(r3a['typical_min_minutes']) if r3a['typical_min_minutes'] else 0
                r3b['typical_min_minutes'] = str(max((val_3_min - val_3a_min), 0))
                
                val_3_max = int(r3['typical_max_minutes']) if r3['typical_max_minutes'] else 0
                val_3a_max = int(r3a['typical_max_minutes']) if r3a['typical_max_minutes'] else 0
                r3b['typical_max_minutes'] = str(max((val_3_max - val_3a_max), 0))
                
                final_rows.append(r3a)
                final_rows.append(r3b)
            
            # Push the unaffected segments directly (2, 4, 5)
            if ('2', d, t) in main_map: final_rows.append(main_map[('2', d, t)])
            if ('4', d, t) in main_map: final_rows.append(main_map[('4', d, t)])
            if ('5', d, t) in main_map: final_rows.append(main_map[('5', d, t)])
            
    print(f"Total rows prepared for final destination: {len(final_rows)}")
    
    with open(FINAL_CSV, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writeheader()
        writer.writerows(final_rows)
        
    print(f"Successfully generated non-destructive augmented output at: {FINAL_CSV}")

if __name__ == '__main__':
    main()
