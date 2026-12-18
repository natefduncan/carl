from dataclasses import dataclass, field
from dataclasses_json import dataclass_json
from typing import List, Dict, Any, Optional, Callable
import numpy as np
from tqdm import tqdm

from carl.model import Model
from carl.config import Config

# Iterations are drawn in fixed-size chunks, each with its own seed spawned from the
# master seed. The chunking doesn't depend on the number of jobs, so a seeded run gives
# the same results whether it runs serially or across any number of workers.
CHUNK_SIZE = 100

@dataclass_json
@dataclass
class Iteration:
    i: int
    assumptions: Dict[str, float] = field(default_factory=dict)
    outputs: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Chunk:
    start: int
    n: int
    seed: np.random.SeedSequence

def make_chunks(nreps: int, seed: Optional[int]) -> List[Chunk]:
    starts = range(0, nreps, CHUNK_SIZE)
    seeds = np.random.SeedSequence(seed).spawn(len(starts))
    return [Chunk(s, min(CHUNK_SIZE, nreps - s), ss) for s, ss in zip(starts, seeds)]

def run_chunk(model: Model, config: Config, chunk: Chunk,
              on_iteration: Optional[Callable[[], None]] = None) -> List[Iteration]:
    rng = np.random.default_rng(chunk.seed)
    results = []
    for i in range(chunk.start, chunk.start + chunk.n):
        iteration = Iteration(i)

        # Assumptions
        for a in config.assumptions:
            new_value = a.distribution.sample(rng)
            model.set_sheet_value(a.range, new_value)
            iteration.assumptions[a.name] = new_value

        model.evaluate()

        # Outputs
        for o in config.outputs:
            iteration.outputs[o.name] = model.get_sheet_values(o.range)
        results.append(iteration)
        if on_iteration:
            on_iteration()
    return results

@dataclass_json
@dataclass
class Simulation:
    model_path: str
    config: Config
    nreps: int
    seed: Optional[int] = None
    jobs: int = 1
    results: List[Iteration] = field(default_factory=list)

    def run(self):
        chunks = make_chunks(self.nreps, self.seed)
        if self.jobs > 1:
            from carl.parallel import run_parallel
            self.results = run_parallel(self.model_path, self.config, chunks, self.jobs, self.nreps)
            return

        model = Model(self.model_path)
        model.load()
        try:
            with tqdm(total=self.nreps) as bar:
                for chunk in chunks:
                    self.results.extend(run_chunk(model, self.config, chunk, lambda: bar.update(1)))
        finally:
            model.close()
