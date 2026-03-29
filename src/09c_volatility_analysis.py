"""
volatility_analysis.py
Calculates the Standard Deviation and Mean of mins_per_km for each segment.
Identifies segments that are 'Unpredictable' (High Volatility) vs 'Reliable' (Low Volatility).
"""
import csv
import statistics
from collections import defaultdict

BASE_CSV = 'pilot_traffic_data_extended.csv'

def run_volatility_analysis():
    segment_data = defaultdict(list)
    
    with open(BASE_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Focus on base 7 segments
            if len(row['segment_id']) == 1:
                segment_data[row['segment_id']].append({
                    'name': row['segment_name'],
                    'val': float(row['mins_per_km'])
                })
                
    results = []
    for sid, points in segment_data.items():
        vals = [p['val'] for p in points]
        name = points[0]['name']
        
        mean_val = statistics.mean(vals)
        std_dev = statistics.stdev(vals) if len(vals) > 1 else 0
        cov = (std_dev / mean_val) if mean_val > 0 else 0 # Coefficient of Variation
        
        results.append({
            'id': sid,
            'name': name,
            'mean': mean_val,
            'std_dev': std_dev,
            'cov': cov
        })
        
    # Sort by COV (Unpredictability)
    results.sort(key=lambda x: x['cov'], reverse=True)
    
    print("\n" + "="*80)
    print("  EDA 3: CONGESTION VOLATILITY (UNPREDICTABILITY INDEX)")
    print("="*80)
    print(f"  {'ID':<4} | {'Segment Name':<25} | {'Mean':<6} | {'StdDev':<6} | {'CoV %':<6}")
    print("-" * 80)
    
    for r in results:
        print(f"  {r['id']:<4} | {r['name']:<25} | {r['mean']:.2f} | {r['std_dev']:.2f} | {r['cov']*100:.1f}%")
        
    print("="*80 + "\n")
    print("  * CoV (Coefficient of Variation) = Unpredictability relative to average speed.")
    print("    Higher CoV = High Commuter Frustration (Random Traffic).")
    print("    Lower CoV = Predictable Flow (Consistent Bottleneck or Fast Road).\n")

if __name__ == '__main__':
    run_volatility_analysis()
