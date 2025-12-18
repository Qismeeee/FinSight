#!/usr/bin/env python3
"""
Create Evaluation Datasets - Wrapper
Runs the actual script from services/fin-ed/scripts/
"""

import sys
import subprocess
from pathlib import Path

# Get the actual script path
script_dir = Path(__file__).parent.parent / "services" / "fin-ed" / "scripts"
actual_script = script_dir / "create_eval_datasets.py"

if not actual_script.exists():
    print(f"Error: Script not found at {actual_script}")
    sys.exit(1)

# Change to fin-ed directory for proper imports
fin_ed_dir = script_dir.parent
sys.path.insert(0, str(fin_ed_dir))

# Run the actual script with all arguments
sys.argv[0] = str(actual_script)
exec(open(actual_script).read())

