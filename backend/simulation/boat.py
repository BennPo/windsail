import csv
from pathlib import Path

import numpy as np
import pandas as pd

def get_boat_polar(boat_type, wind_speed):
    df = pd.read_csv(Path(__file__).with_name("boat_polars") / f"{boat_type}.csv", sep=";", index_col=0)
    tws = df.columns.astype(float)
    at_ws = lambda col: np.interp(wind_speed, tws, col)  # lerp between neighbouring wind speed columns
    one = (df != 0).sum(axis=1) == 1                     # beat/run rows: one non-zero speed per column
    beat, run, full = df[one & (df.index < 90)], df[one & (df.index > 90)], df[(df != 0).all(axis=1)]
    beat_angle, run_angle = at_ws(beat.idxmax()), at_ws(run.idxmax())
    speeds = pd.Series({**{a: at_ws(r) for a, r in full.iterrows()},
                        beat_angle: at_ws(beat.max()), run_angle: at_ws(run.max())}).sort_index()
    return {"beat_angle": beat_angle, "run_angle": run_angle, "polar": speeds}  # polar: TWA -> boat speed

    


