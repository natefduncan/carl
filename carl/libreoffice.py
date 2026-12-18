import os
import sys
from dotenv import load_dotenv
from typing import Any

load_dotenv()

LIBREOFFICE_PATH = os.getenv("LIBREOFFICE_PATH", "/usr/lib/libreoffice")

sys.path.insert(0, f"{LIBREOFFICE_PATH}/program")

# To get working on my operating system (Arch)
os.environ["PATH"] = f"{os.environ['PATH']}:{LIBREOFFICE_PATH}/program"
os.environ["URE_BOOTSTRAP"] = f"vnd.sun.star.pathname:{LIBREOFFICE_PATH}/program/fundamentalrc"
os.environ["UNO_PATH"] = f"{LIBREOFFICE_PATH}/program"
os.environ["LD_LIBRARY_PATH"] = f"{LIBREOFFICE_PATH}/program:{LIBREOFFICE_PATH}/ure/lib"
os.environ["PYTHONPATH"] = f"{LIBREOFFICE_PATH}/program/:{os.environ.get('PYTHONPATH')}"

# LibreOffice's uno.py replaces builtins.__import__ with a hook that re-raises a missing
# module as a plain ImportError rather than ModuleNotFoundError. Libraries that probe for
# optional modules with `except ModuleNotFoundError` (e.g. tqdm >= 4.69) then crash, so
# import them before uno installs its hook.
import tqdm  # noqa: F401

import uno

from ooodev.loader import Lo
from ooodev.calc import CalcDoc

def connect_socket():
    options = Lo.Options(log_level=0)
    Lo.load_office(Lo.ConnectSocket(), opt=options)

def open_doc(path: str) -> CalcDoc:
    doc = CalcDoc.open_doc(path, visible=False)
    # Recalculate once per iteration (see calculate) rather than after every write.
    doc.component.enableAutomaticCalculation(False)
    return doc

def calculate(doc: CalcDoc):
    doc.component.calculate()

def close_socket():
    Lo.close_office()

def get_range(doc: CalcDoc, sheet_name: str, range_a1: str) -> Any:
    """Look up a raw UNO cell range. Callers should cache the result: going through
    ooodev's CalcSheet wrappers rebuilds a lot of state on every access."""
    sheet = doc.component.getSheets().getByName(sheet_name)
    return sheet.getCellRangeByName(range_a1)

def get_range_values(cell_range: Any) -> Any:
    return cell_range.getDataArray()

def get_cell(doc: CalcDoc, sheet_name: str, range_a1: str) -> Any:
    """The top-left cell of a range, for writing. Cache it like get_range."""
    return get_range(doc, sheet_name, range_a1).getCellByPosition(0, 0)

def set_cell_value(cell: Any, value):
    if isinstance(value, str):
        cell.setFormula(value)
    else:
        cell.setValue(float(value))

if __name__=="__main__":
    connect_socket()
    doc = open_doc("test.ods")
    close_socket()

