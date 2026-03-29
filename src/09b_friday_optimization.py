"""
friday_analysis.py
Calculates and compares Friday traffic patterns (Jummah Shift) against the rest of the week.
It answers two questions:
1. Are there unique Friday-specific SOAT spikes for a tactical digital billboard?
2. Does the total volume of any segment on Friday outweigh the entire weekly volume of a weaker segment?
"""
import csv

BASE_CSV = 'pilot_traffic_data_extended.csv'

def run_friday_analysis():
    data = []
    with open(BASE_CSV, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if len(row['segment_id']) == 1:
                data.append(row)
                
    # 1. Total weekly volume per segment (Sum of mins_per_km over all times/days)
    weekly_sum = {}
    friday_sum = {}
    friday_peaks = []
    
    for row in data:
        sid = row['segment_id']
        name = row['segment_name']
        m_val = float(row['mins_per_km'])
        
        if sid not in weekly_sum:
            weekly_sum[sid] = {'sum': 0, 'name': name}
            friday_sum[sid] = {'sum': 0, 'name': name}
            
        weekly_sum[sid]['sum'] += m_val
        
        if row['day_of_week'] == 'Fri':
            friday_sum[sid]['sum'] += m_val
            friday_peaks.append(row)
            
    # Sort Friday Peaks to find Friday-specific SOATs
    friday_peaks.sort(key=lambda x: float(x['mins_per_km']), reverse=True)
    
    print("\n" + "="*80)
    print("  Q1: FRIDAY DOOH (DIGITAL) TACTICAL OPPORTUNITIES")
    print("="*80)
    print("  Top 5 Friday-Specific Congestion Spikes:")
    
    # Track distinct segments for Friday
    seen_segs = set()
    count = 0
    for row in friday_peaks:
        sid = row['segment_id']
        if sid not in seen_segs:
            seen_segs.add(sid)
            print(f"  #{count+1}: Seg {sid} ({row['segment_name']:20s}) -> {row['mins_per_km']} mins/km | Friday at {row['time_slot']}")
            count += 1
            if count == 5: break

    print("\n" + "="*80)
    print("  Q2: REPLACEMENT JUSTIFICATION (Friday Volume vs Weekly Volume)")
    print("="*80)
    
    weekly_list = list(weekly_sum.items())
    friday_list = list(friday_sum.items())
    
    weekly_list.sort(key=lambda x: x[1]['sum']) # Weakest weekly segments first
    friday_list.sort(key=lambda x: x[1]['sum'], reverse=True) # Strongest Friday segments first
    
    print(f"  Weakest Total Weekly Segment:")
    weak_sid, weak_data = weekly_list[0]
    print(f"  - Seg {weak_sid} ({weak_data['name']:20s}): {weak_data['sum']:.2f} total weekly congestion minutes")
    
    print(f"\n  Strongest Total Friday Segments (1 day vs 7 days):")
    for fid, fdata in friday_list[:3]:
        pct = (fdata['sum'] / weak_data['sum']) * 100
        print(f"  - Seg {fid} ({fdata['name']:20s}) Friday Only: {fdata['sum']:.2f} mins ({pct:.1f}% of Seg {weak_sid}'s entire week)")
        
    print("\n" + "="*80 + "\n")

if __name__ == '__main__':
    run_friday_analysis()
