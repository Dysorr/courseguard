"""Start the service from its repository root regardless of working directory."""

import os
from pathlib import Path
import runpy
import sys

root = Path(__file__).resolve().parent.parent
os.chdir(root)
sys.path.insert(0, str(root))
runpy.run_module("scripts.start", run_name="__main__")
