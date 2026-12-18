from dataclasses import dataclass
from dataclasses_json import dataclass_json
from typing import Optional

@dataclass_json
@dataclass
class Model:
    path: str

    def load(self, isolated_dir: Optional[str] = None):
        """isolated_dir: start a private LibreOffice with its profile in this directory,
        for running several at once. The caller deletes it after close()."""
        # Imported here, not at module level: importing uno installs an import hook in
        # this process, and a parallel run's parent must not have it, or spawned workers
        # break while re-importing the parent's modules.
        from carl import libreoffice
        self._lo = libreoffice
        if isolated_dir:
            self._lo.connect_isolated(isolated_dir)
        else:
            self._lo.connect_socket()
        self.doc = self._lo.open_doc(self.path)
        # UNO objects looked up once and reused across iterations. Plain attributes,
        # not dataclass fields, so they stay out of serialization.
        self._cells = {}
        self._ranges = {}

    def office_pid(self) -> Optional[int]:
        return self._lo.office_pid()

    def close(self):
        self._lo.close(self.doc)

    def evaluate(self):
        self._lo.calculate(self.doc)

    def _lookup(self, cache: dict, getter, range_a1: str):
        obj = cache.get(range_a1)
        if obj is None:
            sheet_name, address = range_a1.split("!")
            obj = cache[range_a1] = getter(self.doc, sheet_name, address)
        return obj

    def set_sheet_value(self, range_a1: str, value):
        cell = self._lookup(self._cells, self._lo.get_cell, range_a1)
        self._lo.set_cell_value(cell, value)

    def get_sheet_values(self, range_a1: str):
        cell_range = self._lookup(self._ranges, self._lo.get_range, range_a1)
        return self._lo.get_range_values(cell_range)
