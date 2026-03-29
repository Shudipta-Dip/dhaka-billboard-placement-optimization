# Dhaka Billboard Traffic Optimization

An open-source intelligence engine for Strategic Out-Of-Home (OOH) advertising placement in Dhaka, Bangladesh. This project uses automated Google Maps traffic scraping, OpenStreetMap (OSM) Points of Interest, and NASA satellite data to calculate the mathematically optimal locations for physical and digital billboards.

## The Objective
Traditional billboard placement relies on guesswork or manual foot-traffic counts. This project answers a precise question: **"How many billboards do we need to ensure 80% of commuters on a given corridor see our ad, and exactly where should they be placed?"**

By extracting live travel times (minutes/km) and cross-referencing them with commercial neighborhood density, this model builds a "Composite Volume Index" to solve for maximum passenger reach using a Set Cover optimization algorithm.

## Features
- **Automated Google Maps Scraping:** Extracts historical "Typical Traffic" estimates across 24 hours/7 days without relying on paid Google APIs.
- **The Composite Volume Index (CVI):** Combines slow-speed congestion data with OpenStreetMap commercial density to infer where the most people are stuck for the longest time.
- **Set Cover Optimization:** Mathematically calculates the fewest number of billboard locations required to intersect >80% of all route combinations.
- **Peak Hour & Friday Anomalies:** Isolates academic rush hours and Jummah prayer shifts to recommend targeted Digital (DOOH) burst campaigns.
- **Night Visibility Index:** Integrates NASA VIIRS satellite data and late-night POI mapping to recommend "Night Hubs" for 24-hour illuminated campaigns.

## Project Structure

The repository is organized to follow the data pipeline sequentially:

```
├── data/
│   ├── raw/             # Initial scraped traffic data
│   └── processed/       # Final derived datasets, CVI index, and extended O-D routes
├── docs/                # Project findings and literature
│   ├── analysis_findings.md       # The final strategic OOH recommendations
│   ├── route_profile.md           # Defined corridor anchors (Uttara to Gulisthan)
│   └── reference_literature.pdf   # Academic foundation for transit modeling
├── src/                 # Source code, numbered sequentially for execution
│   ├── 01_google_maps_scraper.py      # Base 3-day data collection
│   ├── 02_split_scraper.py            # Granular sub-segment collection
│   ├── 03_derive_zones.py             # Math derivation of missing segments
│   ├── 04_scheduler.py                # Automation wrapper
│   ├── 05_append_metrics.py           # Calculates distance and Mins/KM
│   ├── 06_extract_osm_poi.py          # Queries Overpass API for commercial anchors
│   ├── 07_calculate_internal_proxy.py # Calculates congestion weighting
│   ├── 08a_optimization_engine.py     # Main 24-hour Set Cover logic
│   ├── 08b_peak_hours_simulation.py   # Isolates Morning/Evening rushes
│   ├── 09a_soat_analysis.py           # Finds Slowest-Of-All-Time gridlocks
│   ├── 09b_friday_optimization.py     # Friday/Weekend variance testing
│   ├── 09c_volatility_analysis.py     # Commuter Frustration Index mapping
│   ├── 10_night_visibility.py         # NASA/OSM late-night visibility scoring
│   └── zz_deprecated_q1_coverage.py   # Initial unweighted algorithm design
```

## How to Run

1. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
   *Note: Ensure you have Google Chrome installed, as the scraper relies on `undetected-chromedriver`.*

2. **Data Collection (Optional):**
   If you wish to collect fresh traffic data for a new month, run the scrapers sequentially (`src/01` through `src/05`). Otherwise, use the provided `data/processed/pilot_traffic_data_extended.csv`.

3. **Run the Math Engine:**
   Execute scripts `06` through `10` in order. These will pull fresh OpenStreetMap architecture data, combine it with the traffic data, and output the mathematical coverage recommendations to the terminal.

4. **Review Findings:**
   The complete interpretation of the algorithms, including the shift to an "85/15 Hybrid Model" (85% budget on Static Daylight Boards, 15% on Tactical Night DOOH), is documented in `docs/analysis_findings.md`.

## Reference Literature

This project’s assumptions regarding peak-hour congestion tails and structural road capacity in Dhaka are grounded in academic literature from the Bangladesh University of Engineering and Technology (BUET):

Hoque, M. S., & Mahmud, S. M. S. (2005). Traffic data collection operations using probe vehicle technique in Dhaka city. *Proceedings of the Eastern Asia Society for Transportation Studies*, *5*, 1419-1434.
