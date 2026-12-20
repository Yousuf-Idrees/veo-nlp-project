"""Build and execute Milestone2_Notebook.ipynb in place (outputs saved inside the notebook)."""

import subprocess
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

HERE = Path(__file__).parent
subprocess.run([sys.executable, str(HERE / "build_notebook.py")], check=True)
path = HERE / "Milestone2_Notebook.ipynb"
nb = nbformat.read(path, as_version=4)
t0 = time.time()
client = NotebookClient(nb, timeout=None, kernel_name="python3", resources={"metadata": {"path": str(HERE)}})
try:
    client.execute()
    print(f"OK: executed all {len(nb.cells)} cells in {(time.time() - t0) / 60:.1f} min", flush=True)
finally:
    nbformat.write(nb, path)  # keep partial outputs even on failure
