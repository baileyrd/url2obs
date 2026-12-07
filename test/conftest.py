import sys
from pathlib import Path

# The modules use flat imports and are run from src/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
