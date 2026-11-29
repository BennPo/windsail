import sys, math
sys.path.insert(0,'backend')
from shapely.geometry import box
from simulation.coastline import Coastline
from simulation.race import Race
from simulation.wind import constant_wind

NM_LAT = 1/60
def lon_nm(nm, lat=50.0): return nm/60/math.cos(math.radians(lat))

def harbour(width_nm, buoy_gap_nm, wind_from, kn=10, seconds=3*3600, verbose=False):
    centre = -3.0
    W, E = centre - lon_nm(width_nm/2), centre + lon_nm(width_nm/2)
    land = box(-3.1, 49.97, W, 50.03).union(box(E, 49.97, -2.9, 50.03))
    cl = Coastline(land, (49.95, -3.1, 50.05, -2.9))
    gap = lon_nm(buoy_gap_nm)
    start = (50.025, E - lon_nm(0.04))
    marks = [(50.015, W + gap), (49.995, centre), (50.0, E - gap)]
    race = Race(start, marks, constant_wind(wind_from, kn), coastline=cl, player=False)
    race.advance(seconds)
    r = race.results()["computer"]
    return r["status"], r["marks_rounded"], r["groundings"], round(r["stuck_s"]), r["elapsed_s"]

if __name__ == "__main__":
    for width in (0.15, 0.25, 0.4):
        for gap in (0.02, 0.04, 0.08):
            row = []
            for wind in (0, 90, 180, 270):
                s, m, g, st, t = harbour(width, gap, wind)
                row.append(f"{wind:3d}:{m}/3{'' if s=='finished' else '!'}")
            print(f"width {width} nm, buoy {gap} nm off the quay ->", "  ".join(row))
