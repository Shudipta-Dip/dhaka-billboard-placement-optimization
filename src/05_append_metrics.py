import csv
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

CSV_FILE = 'pilot_traffic_data_extended.csv'

def main():
    try:
        with open(CSV_FILE, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            headers = reader.fieldnames
            
        print(f"Loaded {len(rows)} rows from {CSV_FILE}.")
        
        # Add the new column header if it doesn't exist
        if 'mins_per_km' not in headers:
            headers.append('mins_per_km')
            
        for r in rows:
            max_m = float(r['typical_max_minutes'])
            dist = float(r['distance_km'])
            
            if dist > 0:
                mins_per_km = round(max_m / dist, 2)
            else:
                mins_per_km = 0.0
                
            r['mins_per_km'] = str(mins_per_km)
            
        # Write back to the exact same file
        with open(CSV_FILE, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=headers)
            writer.writeheader()
            writer.writerows(rows)
            
        print("✅ Successfully appended granular 'mins_per_km' column to pilot_traffic_data_extended.csv")
            
    except Exception as e:
        print(f"Error calculating granular mins/km: {e}")

if __name__ == '__main__':
    main()
