import atexit
import os
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ["EADH_NO_SPEECH"] = "1"                                       # tests never speak
if "EADH_DATA_DIR" not in os.environ:                                    # and never touch real settings
    os.environ["EADH_DATA_DIR"] = tempfile.mkdtemp(prefix="eadh-test-")
    atexit.register(shutil.rmtree, os.environ["EADH_DATA_DIR"], ignore_errors=True)
