import atexit
import os
import pathlib
import shutil
import sys
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ["EADH_NO_SPEECH"] = "1"                                       # tests never speak
if "EADH_DATA_DIR" not in os.environ:                                    # and never touch real settings
    os.environ["EADH_DATA_DIR"] = tempfile.mkdtemp(prefix="eadh-test-")
    atexit.register(shutil.rmtree, os.environ["EADH_DATA_DIR"], ignore_errors=True)


def pytest_addoption(parser):
    parser.addoption("--part", default="1/1", help="2/3 runs the second of three equal parts of the tests")


@pytest.hookimpl(trylast=True)              # after -k has chosen
def pytest_collection_modifyitems(config, items):
    """Long lists of window tests are run in parts, side by side. Every test is in exactly one part."""
    number, parts = map(int, config.getoption("--part").split("/"))
    items[:] = items[number - 1::parts]
