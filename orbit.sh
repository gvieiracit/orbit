#!/bin/bash
# Orbit CLI wrapper - automatically activates virtual environment

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

# Activate virtual environment
source venv/bin/activate

# Run orbit with all arguments
python orbit.py "$@"

