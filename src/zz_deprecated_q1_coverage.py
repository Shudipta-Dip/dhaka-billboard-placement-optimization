"""
Q1: Baseline Set Cover Algorithm
Calculates the minimum number of billboards required to cover 80%+ of the 
28 possible Route Combinations (assuming equal volume distribution).

To run this script:
python q1_billboard_coverage.py
"""
import itertools
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# The 7 consecutive segments
segments = [1, 2, 3, 4, 5, 6, 7]

# Generate all 28 valid Origin-Destination permutations (one-way)
routes = []
for i in range(1, 8):
    for j in range(i, 8):
        routes.append(list(range(i, j + 1)))

total_routes = len(routes)
print(f"Total possible route combinations: {total_routes}\n")

def count_coverage(billboard_locations):
    """Returns number of routes that cross at least one billboard location."""
    covered = 0
    for r in routes:
        if any(board in r for board in billboard_locations):
            covered += 1
    return covered

# Try placing 1, 2, 3, etc. billboards to find optimal coverage
target_coverage = 0.80 * total_routes

for num_boards in range(1, 8):
    best_coverage = 0
    best_combo = None
    
    # Check all combinations of billboard placements of length `num_boards`
    for test_combo in itertools.combinations(segments, num_boards):
        cov = count_coverage(test_combo)
        if cov > best_coverage:
            best_coverage = cov
            best_combo = test_combo
            
    pct = (best_coverage / total_routes) * 100
    print(f"Placing {num_boards} billboard(s) structurally maxes out at:")
    print(f"  Best Locations: Segments {best_combo}")
    print(f"  Coverage: {best_coverage}/{total_routes} routes ({pct:.1f}%)\n")
    
    if best_coverage >= target_coverage:
        print(f"✅ TARGET REACHED: We need {num_boards} billboards placed at {best_combo} " 
              f"to cover {pct:.1f}% of the route combinations.")
        break
