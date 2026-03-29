"""
soat_analysis.py
Exploratory Data Analysis: Identifies the 'Slowest Of All Time' (SOAT) points.
Filters the 7 base segments and sorts by mins_per_km descending to find the top 5 absolute worst congestion points.
"""
import csv

BASE_CSV = 'pilot_traffic_data_extended.csv'

def find_soat():
    data = []
    with open(BASE_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # We only care about the base 7 segments for physical billboard placement
            if len(row['segment_id']) == 1:
                data.append(row)
                
    # Find the maximum mins_per_km for each distinct segment
    best_per_seg = {}
    for row in data:
        sid = row['segment_id']
        m_val = float(row['mins_per_km'])
        
        if sid not in best_per_seg or m_val > float(best_per_seg[sid]['mins_per_km']):
            best_per_seg[sid] = row
            
    # Sort distinct segments by their absolute worst moment
    distinct_soats = list(best_per_seg.values())
    distinct_soats.sort(key=lambda x: float(x['mins_per_km']), reverse=True)
    
    print("\n" + "="*80)
    print("  THE TOP 5 DISTINCT LOCATION SOAT (SLOWEST-OF-ALL-TIME) Prime Moments")
    print("="*80)
    
    for i, row in enumerate(distinct_soats[:5]):
        print(f"  #{i+1}: Seg {row['segment_id']} ({row['segment_name']:20s}) -> {row['mins_per_km']} mins/km | Prime Time: {row['day_of_week']} at {row['time_slot']:8s}")
        
    print("="*80 + "\n")

if __name__ == '__main__':
    find_soat()
