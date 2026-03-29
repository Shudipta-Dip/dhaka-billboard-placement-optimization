"""
Internal Traffic Volume Proxy: Minutes/Km Tracker.
Uses the baseline scraped data to measure segment congestion and density.
"""
import csv
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

CSV_FILE = 'pilot_traffic_data_final.csv'
CSV_OUT = 'internal_proxy.csv'

def main():
    try:
        with open(CSV_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            
        print(f"Loaded {len(rows)} data points.")
        
        # Accumulate total max_minutes and count for each segment
        seg_totals = defaultdict(lambda: {'total_mins': 0, 'count': 0, 'dist': 0.0, 'name': ''})
        
        for r in rows:
            sid = r['segment_id']
            # We want to use the upper bound congestion time as the proxy for peak density
            max_m = int(r['typical_max_minutes'])
            dist = float(r['distance_km'])
            
            seg_totals[sid]['total_mins'] += max_m
            seg_totals[sid]['count'] += 1
            if seg_totals[sid]['dist'] == 0.0:
                seg_totals[sid]['dist'] = dist
                seg_totals[sid]['name'] = r['segment_name']
                
        results = []
        for sid, data in seg_totals.items():
            if data['dist'] == 0:
                continue
                
            avg_mins = data['total_mins'] / data['count']
            mins_per_km = avg_mins / data['dist']
            
            results.append({
                'segment_id': sid,
                'segment_name': data['name'],
                'avg_max_minutes': round(avg_mins, 2),
                'distance_km': data['dist'],
                'mins_per_km': round(mins_per_km, 2)
            })
            
        # Normalize the mins_per_km score between 0.0 and 1.0 to get the Internal Score
        max_rate = max(r['mins_per_km'] for r in results)
        
        print("\nInternal Traffic Volume Scores (Mins/KM):")
        print("-" * 50)
        
        results.sort(key=lambda x: int(x['segment_id']))
        for r in results:
            normalized = r['mins_per_km'] / max_rate
            r['internal_volume_score'] = round(normalized, 3)
            print(f"[{r['segment_id']}] {r['segment_name']:35s} -> {r['mins_per_km']} min/km | Score: {r['internal_volume_score']}")
            
        # Output the scores to CSV
        with open(CSV_OUT, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=results[0].keys())
            writer.writeheader()
            writer.writerows(results)
            
        print(f"\n✅ Saved Internal Proxy scores to {CSV_OUT}")
        
    except Exception as e:
        print(f"Error calculating Internal Proxy: {e}")

if __name__ == '__main__':
    main()
