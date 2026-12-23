"""Run the full CallQALens demo: synthetic labelled transcripts ->
validation sanity gate -> test evaluation -> outputs/ (charts, QA
report + ranked coaching queue)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from callqalens.cli import run_demo

if __name__ == "__main__":
    run_demo()
