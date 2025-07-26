import numpy as np
from dataclasses import dataclass
from dataclasses_json import dataclass_json


@dataclass_json
@dataclass
class Distribution:

    def __init__(self, name, kwargs):
        self.name = name
        self.kwargs = kwargs

    def sample(self, rng) -> float:
        func = getattr(rng, self.name)
        return float(func(size=1, **self.kwargs)[0])
