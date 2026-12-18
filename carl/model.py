from dataclasses import dataclass
from dataclasses_json import dataclass_json
from carl import libreoffice

@dataclass_json
@dataclass
class Model:
    path: str

    def load(self):
        libreoffice.connect_socket()
        self.doc = libreoffice.open_doc(self.path)
        # UNO objects looked up once and reused across iterations. Plain attributes,
        # not dataclass fields, so they stay out of serialization.
        self._cells = {}
        self._ranges = {}

    def close(self):
        libreoffice.close_socket()

    def evaluate(self):
        libreoffice.calculate(self.doc)

    def _lookup(self, cache: dict, getter, range_a1: str):
        obj = cache.get(range_a1)
        if obj is None:
            sheet_name, address = range_a1.split("!")
            obj = cache[range_a1] = getter(self.doc, sheet_name, address)
        return obj

    def set_sheet_value(self, range_a1: str, value):
        cell = self._lookup(self._cells, libreoffice.get_cell, range_a1)
        libreoffice.set_cell_value(cell, value)

    def get_sheet_values(self, range_a1: str):
        cell_range = self._lookup(self._ranges, libreoffice.get_range, range_a1)
        return libreoffice.get_range_values(cell_range)
