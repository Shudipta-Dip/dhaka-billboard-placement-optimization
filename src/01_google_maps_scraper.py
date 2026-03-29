"""
Google Maps Traffic Data Scraper (Selenium)
============================================
Scrapes "typical" travel time data from Google Maps' "Depart at" feature
for predefined route segments. Outputs a structured CSV for billboard
placement analysis.

Usage:
    python scraper.py                    # Run full scrape for all segments
    python scraper.py --test             # Test on 1 segment, 2 time slots
    python scraper.py --resume           # Resume from last saved progress
"""

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import (
    TimeoutException, NoSuchElementException, StaleElementReferenceException
)
import csv
import os
import re
import sys
import time
import json
import argparse
from datetime import datetime

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────

SEGMENTS = [
    {
        "id": 1,
        "name": "Uttara -> Kuril",
        "origin": "Uttara Bus Stand, Uttara, Dhaka",
        "destination": "Kuril Bishwa Road Bus Stop, Dhaka",
        "ses_weight": 1.4,
    },
    {
        "id": 2,
        "name": "Kuril -> Badda",
        "origin": "Kuril Bishwa Road Bus Stop, Dhaka",
        "destination": "Badda Bus Stand, Dhaka",
        "ses_weight": 1.0,
    },
    {
        "id": 3,
        "name": "Badda -> Malibag",
        "origin": "Badda Bus Stand, Dhaka",
        "destination": "Malibag Bus Stop, Dhaka",
        "ses_weight": 1.0,
    },
    {
        "id": 4,
        "name": "Malibag -> Shantinagar",
        "origin": "Malibag Bus Stop, Dhaka",
        "destination": "Shantinagar Bus Stop, Dhaka",
        "ses_weight": 1.3,
    },
    {
        "id": 5,
        "name": "Shantinagar -> Gulisthan",
        "origin": "Shantinagar Bus Stop, Dhaka",
        "destination": "Gulisthan Bus Stand, Dhaka",
        "ses_weight": 1.2,
    },
]

# Days of the week mapped to Google Maps' day labels
DAYS_OF_WEEK = [
    "Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"
]

# 48 time slots (every 30 mins) — formatted as Google Maps expects
TIME_SLOTS = []
for h in range(24):
    for m in [0, 30]:
        period = "AM" if h < 12 else "PM"
        display_h = h if h <= 12 else h - 12
        if display_h == 0:
            display_h = 12
        TIME_SLOTS.append(f"{display_h}:{m:02d} {period}")

OUTPUT_CSV = "pilot_traffic_data.csv"
PROGRESS_FILE = "scraper_progress.json"
CSV_HEADERS = [
    "segment_id", "segment_name", "day_of_week", "time_slot",
    "typical_min_minutes", "typical_max_minutes",
    "route_name", "distance_km", "ses_weight", "scraped_at"
]

# ─────────────────────────────────────────────
# HELPER: Parse "typically X–Y min" text
# ─────────────────────────────────────────────

def parse_typical_time(text):
    """
    Parse text like:
      "typically 12–20 min"
      "typically 30 min to 1 hr 10 min"
      "typically 1 hr 5 min – 1 hr 30 min"
    Returns (min_minutes, max_minutes) as integers.
    """
    if not text:
        return (None, None)

    text = text.lower().strip()

    # Remove "typically" prefix
    text = text.replace("typically", "").strip()

    def time_str_to_minutes(s):
        """Convert a time string like '1 hr 30 min' or '45 min' to int minutes."""
        s = s.strip()
        total = 0
        hr_match = re.search(r'(\d+)\s*hr', s)
        min_match = re.search(r'(\d+)\s*min', s)
        if hr_match:
            total += int(hr_match.group(1)) * 60
        if min_match:
            total += int(min_match.group(1))
        return total if total > 0 else None

    # Try splitting by common separators
    # Pattern: "X min to Y min" or "X–Y min" or "X – Y min"
    parts = None

    # Check for "to" separator
    if " to " in text:
        parts = text.split(" to ", 1)
    # Check for dash/en-dash separators
    elif "–" in text:
        parts = text.split("–", 1)
    elif "-" in text and "hr" not in text.split("-")[0]:
        parts = text.split("-", 1)

    if parts and len(parts) == 2:
        left, right = parts[0].strip(), parts[1].strip()
        # If the left part is just a number (e.g., "12" from "12–20 min"),
        # we need to infer it's minutes
        right_minutes = time_str_to_minutes(right)
        left_minutes = time_str_to_minutes(left)
        if left_minutes is None and left.isdigit():
            left_minutes = int(left)
        return (left_minutes, right_minutes)
    else:
        # Single value like "20 min"
        val = time_str_to_minutes(text)
        return (val, val)


def parse_distance(text):
    """Parse distance like '6.6 km' or '12.1 km' into float."""
    if not text:
        return None
    match = re.search(r'([\d.]+)\s*km', text.lower())
    return float(match.group(1)) if match else None


# ─────────────────────────────────────────────
# SELENIUM: Browser setup
# ─────────────────────────────────────────────

def create_driver():
    """Create an undetected Chrome driver instance."""
    options = uc.ChromeOptions()
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--lang=en-US")
    prefs = {"intl.accept_languages": "en,en_US"}
    options.add_experimental_option("prefs", prefs)

    driver = uc.Chrome(options=options, version_main=146)
    driver.implicitly_wait(5)
    return driver


# ─────────────────────────────────────────────
# SELENIUM: Navigate to directions
# ─────────────────────────────────────────────

def dismiss_popups(driver):
    """Aggressively dismiss all popups, surveys, and overlays."""
    # Method 1: Close button (X)
    try:
        close_btns = driver.find_elements(By.CSS_SELECTOR, 'button[aria-label="Close"]')
        for btn in close_btns:
            try:
                driver.execute_script("arguments[0].click();", btn)
                time.sleep(0.3)
            except Exception:
                pass
    except Exception:
        pass

    # Method 2: "No thanks" survey button
    try:
        no_thanks = driver.find_elements(By.XPATH, '//button[contains(text(),"No thanks")]')
        for btn in no_thanks:
            try:
                driver.execute_script("arguments[0].click();", btn)
                time.sleep(0.3)
            except Exception:
                pass
    except Exception:
        pass

    # Method 3: Remove survey iframes/overlays via JavaScript
    try:
        driver.execute_script("""
            // Remove survey prompts
            document.querySelectorAll('[class*="survey"], [class*="promo"], [class*="modal"]').forEach(
                el => el.remove()
            );
            // Remove any overlay divs blocking clicks
            document.querySelectorAll('div[style*="z-index"][style*="position: fixed"]').forEach(
                el => el.remove()
            );
        """)
    except Exception:
        pass


def js_click(driver, element):
    """Click an element using JavaScript (bypasses overlay interception)."""
    driver.execute_script("arguments[0].click();", element)


def navigate_to_directions(driver, origin, destination):
    """
    Navigate to Google Maps directions page with origin and destination
    pre-filled using URL parameters. Forces English locale via hl=en.
    """
    from urllib.parse import quote
    base_url = "https://www.google.com/maps/dir/"
    origin_encoded = quote(origin)
    dest_encoded = quote(destination)
    # Force English locale with hl=en
    url = f"{base_url}{origin_encoded}/{dest_encoded}/?hl=en"

    driver.get(url)
    time.sleep(7)  # Let the page fully load

    # Dismiss popups aggressively
    dismiss_popups(driver)
    time.sleep(1)
    dismiss_popups(driver)  # Double pass

    # Wait for route results to appear
    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div.UgZKXd, [data-trip-index="0"]'))
        )
        print("  [OK] Route results loaded.")
    except TimeoutException:
        print("  [WARN] Route results did not load within 15s, continuing anyway...")


def switch_to_depart_at(driver):
    """
    Click the 'Leave now' dropdown and select 'Depart at'.
    IMPORTANT: There are multiple button.e2moi elements on the page (Search, Gas,
    EV charging, Hotels, Leave now). We must target the correct one.
    """
    try:
        # Dismiss any lingering popups before clicking
        dismiss_popups(driver)
        time.sleep(0.5)

        dropdown = None

        # Strategy 1: Find all e2moi buttons and pick the one with "Leave now" text
        e2moi_buttons = driver.find_elements(By.CSS_SELECTOR, 'button.e2moi')
        for btn in e2moi_buttons:
            text = btn.text.strip().lower()
            if 'leave' in text or 'depart' in text:
                dropdown = btn
                break

        # Strategy 2: If not found by text, the "Leave now" is always the LAST e2moi
        if not dropdown and e2moi_buttons:
            dropdown = e2moi_buttons[-1]

        # Strategy 3: Find by the inner span text
        if not dropdown:
            try:
                leave_span = driver.find_element(By.XPATH,
                    '//span[contains(text(),"Leave now")]/..'
                )
                # Go up to the button parent
                dropdown = leave_span if leave_span.tag_name == 'button' else leave_span.find_element(By.XPATH, './ancestor::button')
            except NoSuchElementException:
                pass

        if not dropdown:
            print("  [WARN] Could not find the 'Leave now' dropdown button.")
            return False

        print(f"  [OK] Found dropdown: '{dropdown.text.strip()[:30]}'")

        # Try multiple click strategies with retries
        depart_options = None
        for attempt in range(3):
            # Click the dropdown
            if attempt == 0:
                js_click(driver, dropdown)
            elif attempt == 1:
                # Try scroll + native click
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", dropdown)
                time.sleep(0.5)
                try:
                    dropdown.click()
                except Exception:
                    js_click(driver, dropdown)
            else:
                # Try ActionChains
                from selenium.webdriver.common.action_chains import ActionChains
                ActionChains(driver).move_to_element(dropdown).pause(0.3).click().perform()

            time.sleep(2 + attempt)  # Increasing wait time

            # Look for the dropdown menu items
            menu_items = driver.find_elements(By.CSS_SELECTOR, 'div[role="menuitemradio"]')
            print(f"  [DEBUG] Attempt {attempt+1}: found {len(menu_items)} menuitemradio elements")

            if menu_items:
                depart_options = menu_items
                break

            # If no menu items found, the click might not have worked
            # Try dismissing popups and retry
            dismiss_popups(driver)
            time.sleep(1)

        if not depart_options:
            print("  [WARN] Could not open the departure dropdown menu after 3 attempts.")
            return False

        # Click "Depart at" - it's the 2nd menuitemradio option
        if len(depart_options) >= 2:
            js_click(driver, depart_options[1])  # "Depart at" is always the 2nd option
            time.sleep(2)
            print("  [OK] Switched to 'Depart at' mode.")
            return True
        else:
            # Fallback: try by text
            for opt in depart_options:
                if 'depart' in opt.text.lower():
                    js_click(driver, opt)
                    time.sleep(2)
                    return True
            print("  [WARN] Could not find 'Depart at' in menu options.")
            return False

    except Exception as e:
        print(f"  [WARN] Could not switch to 'Depart at': {e}")
        return False


def set_time(driver, target_time_str):
    """
    Set the departure time by clearing and typing into the time input field.
    Uses the specific class 'LgGJQc' for the time input.
    target_time_str format: "8:00 AM"
    """
    try:
        # Try the known class first
        time_input = None
        try:
            time_input = driver.find_element(By.CSS_SELECTOR, 'input.LgGJQc')
        except NoSuchElementException:
            # Fallback: look for any time-related input
            inputs = driver.find_elements(By.TAG_NAME, 'input')
            for inp in inputs:
                aria = inp.get_attribute('aria-label') or ''
                if 'time' in aria.lower() or 'hour' in aria.lower():
                    time_input = inp
                    break

        if time_input:
            time_input.click()
            time.sleep(0.3)
            time_input.send_keys(Keys.CONTROL + "a")
            time_input.send_keys(target_time_str)
            time_input.send_keys(Keys.ENTER)
            time.sleep(2.5)
            return True
        else:
            print(f"  [INFO] Time input not found.")
            return False
    except Exception as e:
        print(f"  [WARN] set_time error: {e}")
        return False


def set_day_by_navigation(driver, target_day_abbr):
    """
    Navigate to the target day using the date arrows.
    Uses class-based selectors (O4EvX for date button, oafJhe for next arrow).
    """
    max_attempts = 14  # Two full weeks max
    for attempt in range(max_attempts):
        try:
            # Read the current date from the date button
            date_btn = driver.find_element(By.CSS_SELECTOR, 'button.O4EvX')
            current_text = date_btn.text.strip()  # e.g. "Wed, Mar 25" or "Thu, Mar 26"

            # Extract the day abbreviation (first 3 chars before comma)
            if ',' in current_text:
                current_day = current_text.split(',')[0].strip()[:3]
            else:
                current_day = current_text[:3]

            if current_day.lower() == target_day_abbr.lower():
                return True

            # Click the NEXT day arrow (the second oafJhe button, which is for date)
            # The arrow buttons near the date selector
            next_arrows = driver.find_elements(By.CSS_SELECTOR, 'button.oafJhe')
            # The date next-arrow is typically the 2nd oafJhe button on the page
            # (1st is for time "Later trips", 2nd is for date "Next day")
            if len(next_arrows) >= 2:
                next_arrows[1].click()
            elif len(next_arrows) == 1:
                next_arrows[0].click()
            time.sleep(1.5)

        except Exception as e:
            print(f"  [WARN] Day navigation error (attempt {attempt}): {e}")
            return False
    return False


def extract_route_data(driver):
    """
    Extract the travel time, route name, and distance from the first
    driving route result. Uses both XPath text search and class-based selectors.
    """
    result = {
        "typical_text": None,
        "route_name": None,
        "distance_km": None,
    }

    try:
        # Find all route cards
        route_cards = driver.find_elements(By.CSS_SELECTOR, 'div.UgZKXd')
        if not route_cards:
            # Fallback: try getting any element with 'typically' text
            pass

        # The "typically X-Y min" text
        # Try English first, then Bengali keyword
        for keyword in ['typically', 'Typically']:
            typical_elements = driver.find_elements(By.XPATH,
                f'//*[contains(text(),"{keyword}")]'
            )
            for el in typical_elements:
                text = el.text.strip()
                if ('min' in text.lower() or 'hr' in text.lower() or
                    'minute' in text.lower() or 'hour' in text.lower()):
                    result["typical_text"] = text
                    break
            if result["typical_text"]:
                break

        # Route name (e.g., "via Dhaka - Mymensingh Rd/N3")
        via_elements = driver.find_elements(By.XPATH,
            '//*[contains(text(),"via ")]'
        )
        for el in via_elements:
            text = el.text.strip()
            if text.lower().startswith('via '):
                result["route_name"] = text
                break

        # Distance — look for text matching pattern like "6.6 km"
        all_spans = driver.find_elements(By.TAG_NAME, 'span')
        all_divs = driver.find_elements(By.TAG_NAME, 'div')
        for el in all_spans + all_divs:
            text = el.text.strip()
            if re.match(r'^[\d.]+\s*km$', text):
                result["distance_km"] = parse_distance(text)
                break

    except Exception as e:
        print(f"  [ERROR] Data extraction failed: {e}")

    return result


# ─────────────────────────────────────────────
# PROGRESS TRACKING (crash-safe checkpointing)
# ─────────────────────────────────────────────

def load_progress():
    """Load progress from JSON file. Converts list to set for O(1) lookups."""
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, "r") as f:
            data = json.load(f)
        # Migrate list -> set (stored as list in JSON)
        if isinstance(data.get("completed"), list):
            data["completed_set"] = set(data["completed"])
        else:
            data["completed_set"] = set()
        return data
    return {
        "completed": [],
        "completed_set": set(),
        "started_at": datetime.now().isoformat(),
        "total_scraped": 0,
        "total_errors": 0,
    }


def save_progress(progress):
    """Save progress to JSON file with metadata."""
    # Prepare serializable copy (set -> list)
    save_data = {
        "completed": list(progress.get("completed_set", set())),
        "started_at": progress.get("started_at", ""),
        "last_saved_at": datetime.now().isoformat(),
        "total_scraped": progress.get("total_scraped", 0),
        "total_errors": progress.get("total_errors", 0),
    }
    # Write to temp file first, then rename (atomic on most OS)
    tmp_file = PROGRESS_FILE + ".tmp"
    with open(tmp_file, "w") as f:
        json.dump(save_data, f, indent=2)
    # Atomic replace
    if os.path.exists(PROGRESS_FILE):
        os.remove(PROGRESS_FILE)
    os.rename(tmp_file, PROGRESS_FILE)


def is_completed(progress, segment_id, day, time_slot):
    """Check if a specific data point has already been scraped (O(1))."""
    key = f"{segment_id}_{day}_{time_slot}"
    return key in progress.get("completed_set", set())


def mark_completed(progress, segment_id, day, time_slot):
    """Mark a data point as completed."""
    key = f"{segment_id}_{day}_{time_slot}"
    progress.setdefault("completed_set", set()).add(key)
    progress["total_scraped"] = progress.get("total_scraped", 0) + 1


# ─────────────────────────────────────────────
# CSV OUTPUT
# ─────────────────────────────────────────────

def init_csv():
    """Initialize CSV file with headers if it doesn't exist."""
    if not os.path.exists(OUTPUT_CSV):
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADERS)


def append_to_csv(row_data):
    """Append a single row to the CSV with flush for crash safety."""
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(row_data)
        f.flush()
        os.fsync(f.fileno())  # Force write to disk


# ─────────────────────────────────────────────
# MAIN SCRAPING LOOP
# ─────────────────────────────────────────────

def scrape_segment(driver, segment, days_to_scrape, times_to_scrape, progress, total_planned):
    """Scrape all time slots for a single segment."""
    seg_total = len(days_to_scrape) * len(times_to_scrape)
    seg_skipped = 0
    seg_scraped = 0
    seg_errors = 0

    print(f"\n{'='*60}")
    print(f"  SEGMENT {segment['id']}/{len(SEGMENTS)}: {segment['name']}")
    print(f"  Origin: {segment['origin']}")
    print(f"  Destination: {segment['destination']}")
    print(f"  Data points for this segment: {seg_total}")
    print(f"{'='*60}")

    # Navigate to the directions page
    navigate_to_directions(driver, segment["origin"], segment["destination"])

    # Switch to "Depart at" mode
    if not switch_to_depart_at(driver):
        print("  [ERROR] Failed to switch to 'Depart at' mode. Skipping segment.")
        return

    for day in days_to_scrape:
        print(f"\n  --- Day: {day} ---")

        # Navigate to the correct day
        set_day_by_navigation(driver, day)

        for time_slot in times_to_scrape:
            if is_completed(progress, segment["id"], day, time_slot):
                seg_skipped += 1
                continue

            done_so_far = progress.get("total_scraped", 0)
            pct = (done_so_far / total_planned * 100) if total_planned > 0 else 0
            print(f"    [{day} {time_slot}] ({done_so_far}/{total_planned} = {pct:.1f}%) ", end="")

            try:
                # Set the time
                set_time(driver, time_slot)
                time.sleep(2)  # Wait for results to update

                # Extract data
                data = extract_route_data(driver)

                # Parse the typical time
                min_min, max_min = parse_typical_time(data["typical_text"])

                # Build the CSV row
                row = [
                    segment["id"],
                    segment["name"],
                    day,
                    time_slot,
                    min_min,
                    max_min,
                    data["route_name"],
                    data["distance_km"],
                    segment["ses_weight"],
                    datetime.now().isoformat(),
                ]
                append_to_csv(row)
                mark_completed(progress, segment["id"], day, time_slot)
                seg_scraped += 1

                # Save checkpoint every data point
                save_progress(progress)

                print(f"[OK] {data['typical_text'] or 'NO DATA'}")

                # Human-like delay (2-4 seconds)
                time.sleep(2 + (hash(time_slot) % 3))

            except Exception as e:
                print(f"[FAIL] ERROR: {e}")
                seg_errors += 1
                progress["total_errors"] = progress.get("total_errors", 0) + 1
                save_progress(progress)  # Save on error too
                time.sleep(3)

    # Segment summary
    print(f"\n  >> Segment {segment['id']} done: {seg_scraped} scraped, {seg_skipped} skipped, {seg_errors} errors")


def main():
    parser = argparse.ArgumentParser(description="Google Maps Traffic Scraper")
    parser.add_argument("--test", action="store_true", help="Test mode: 1 segment, 2 time slots")
    parser.add_argument("--resume", action="store_true", help="Resume from last progress")
    parser.add_argument("--fresh", action="store_true", help="Start fresh (ignore previous progress)")
    parser.add_argument("--segment", type=int, help="Scrape a specific segment ID only")
    args = parser.parse_args()

    # Initialize CSV
    init_csv()

    # Load progress: auto-resume unless --fresh or --test
    if args.fresh or args.test:
        progress = {
            "completed": [],
            "completed_set": set(),
            "started_at": datetime.now().isoformat(),
            "total_scraped": 0,
            "total_errors": 0,
        }
    else:
        progress = load_progress()

    # Determine scope
    if args.test:
        segments_to_scrape = [SEGMENTS[0]]
        days = ["Wed"]
        times = TIME_SLOTS[:2]  # Just 12:00 AM and 12:30 AM
        print(">>> TEST MODE: 1 segment, 1 day, 2 time slots <<<")
    elif args.segment:
        segments_to_scrape = [s for s in SEGMENTS if s["id"] == args.segment]
        days = DAYS_OF_WEEK
        times = TIME_SLOTS
    else:
        segments_to_scrape = SEGMENTS
        days = DAYS_OF_WEEK
        times = TIME_SLOTS

    total_queries = len(segments_to_scrape) * len(days) * len(times)
    already_done = len(progress.get("completed_set", set()))
    remaining = total_queries - already_done

    print(f"\n{'='*60}")
    print(f"  SCRAPER CONFIGURATION")
    print(f"  Segments: {len(segments_to_scrape)} ({', '.join(s['name'] for s in segments_to_scrape)})")
    print(f"  Days: {len(days)} | Time slots: {len(times)}")
    print(f"  Total queries: {total_queries}")
    print(f"  Already completed: {already_done}")
    print(f"  Remaining: {remaining}")
    print(f"  Estimated time: ~{remaining * 5 // 60} min ({remaining * 5 / 3600:.1f} hrs)")
    print(f"  Checkpoint file: {PROGRESS_FILE}")
    print(f"  Output CSV: {OUTPUT_CSV}")
    print(f"{'='*60}\n")

    if remaining == 0:
        print("All queries already completed! Nothing to do.")
        return

    # Scrape each segment with a fresh browser instance
    driver = None
    try:
        for seg_idx, segment in enumerate(segments_to_scrape):
            # Restart browser for each segment (fixes stale DOM issue)
            if driver is not None:
                print("\n  [INFO] Restarting browser for next segment...")
                try:
                    driver.quit()
                except Exception:
                    pass
                time.sleep(3)

            print("Launching Chrome browser...")
            driver = create_driver()
            scrape_segment(driver, segment, days, times, progress, total_queries)

        final_done = progress.get("total_scraped", 0)
        final_err = progress.get("total_errors", 0)
        print(f"\n{'='*60}")
        print(f"  SCRAPING COMPLETE!")
        print(f"  Total scraped: {final_done}")
        print(f"  Total errors: {final_err}")
        print(f"  Data saved to: {OUTPUT_CSV}")
        print(f"{'='*60}")

    except KeyboardInterrupt:
        print(f"\n\n[INTERRUPTED] Progress saved ({progress.get('total_scraped', 0)} data points).")
        print(f"Run again (auto-resumes) or use --fresh to start over.")
    except Exception as e:
        print(f"\n[FATAL ERROR] {e}")
        print(f"Progress saved ({progress.get('total_scraped', 0)} data points).")
        print(f"Run again (auto-resumes) or use --fresh to start over.")
    finally:
        save_progress(progress)
        if driver:
            try:
                driver.quit()
            except Exception:
                pass


if __name__ == "__main__":
    main()
