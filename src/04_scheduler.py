import json
import os
import time
import subprocess
import sys

# Ensure logs can be seen properly
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

MAIN_PROGRESS_FILE = 'scraper_progress.json'
SPLIT_SCRAPER_SCRIPT = 'scraper_split.py'
DERIVER_SCRIPT = 'derive_zones.py'
TARGET_COUNT = 1680

print("Scheduler started. Monitoring main scraper...")
print(f"Waiting for {MAIN_PROGRESS_FILE} to reach {TARGET_COUNT} completed data points.")

while True:
    if os.path.exists(MAIN_PROGRESS_FILE):
        try:
            with open(MAIN_PROGRESS_FILE, 'r', encoding='utf-8') as f:
                progress = json.load(f)
            
            completed = progress.get('completed', [])
            count = len(completed)
            
            print(f"[{time.strftime('%H:%M:%S')}] Current completed points: {count}/{TARGET_COUNT}")
            
            if count >= TARGET_COUNT:
                print(f"\nTarget {TARGET_COUNT} reached! Main scraper has finished.")
                break
        except Exception as e:
            # File might be locked or mid-write, ignore and retry in next loop
            pass
            
    # Check every 2 minutes
    time.sleep(120)

print("\nGiving main scraper a short grace period to cleanly finish saving...")
time.sleep(30)

print("\n" + "="*50)
print(f"Step 1: Running {SPLIT_SCRAPER_SCRIPT}...")
print("="*50)
# Start the split scraper. We're using polling loop inside it so it operates independently
subprocess.run(['python', SPLIT_SCRAPER_SCRIPT, '--fresh'], check=False)

print("\n" + "="*50)
print(f"Step 2: Running {DERIVER_SCRIPT}...")
print("="*50)
# Start the deriver script to merge all data and subtract the zone times
subprocess.run(['python', DERIVER_SCRIPT], check=False)

print("\nScheduler workflow has completed successfully.")
