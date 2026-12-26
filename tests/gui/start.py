"""Started by run_gui.py on the separate desktop."""
import pathlib
import sys

import pytest

if __name__ == "__main__":
    out = open(sys.argv[1], "w", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = out
    code = pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", *(sys.argv[2:] or [str(pathlib.Path(__file__).parent)])])
    out.flush()
    import os
    import shutil
    shutil.rmtree(os.environ.get("EADH_DATA_DIR", "none"), ignore_errors=True)
    os._exit(int(code))
