"""Compatibility launcher for `streamlit run src/main.py`."""
import sys
from pathlib import Path

# Streamlit adds the script directory, so also expose the repository root.
root = str(Path(__file__).resolve().parent.parent)
if root not in sys.path:
    sys.path.insert(0, root)

from app import render_app

if __name__ == "__main__":
    render_app()
