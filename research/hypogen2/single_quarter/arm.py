"""One arm. The code is that of ../tw_income: the copied rows, the refused file and the fixed clock are the same."""
from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().parents[1] / "tw_income" / "arm.py"), run_name="__main__")
