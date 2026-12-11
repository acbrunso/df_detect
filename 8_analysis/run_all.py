"""Run the five analysis steps in order. Takes the same --meta and --out options as each step."""
import subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEPS = ["1_half_life/half_life.py", "2_decay_profiles/decay_profiles.py", "3_outcomes/outcomes.py",
         "4_h2_cross_detector/h2_mcnemar.py", "5_tables/make_tables.py",
         "6_image_strips/image_strips.py"]

for s in STEPS:
    print(f"\n=== {s.split('/')[0]} ===", flush=True)
    r = subprocess.run([sys.executable, str(HERE / s)] + sys.argv[1:])
    if r.returncode:
        sys.exit(f"{s} stopped with an error; the later steps were not run.")
