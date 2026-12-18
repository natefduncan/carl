"""Run simulation chunks across worker processes, one private LibreOffice per worker."""
import multiprocessing as mp
import os
import shutil
import signal
import tempfile
from multiprocessing.util import Finalize
from pathlib import Path
from typing import List

from tqdm import tqdm

from carl.config import Config
from carl.model import Model
from carl.simulation import Chunk, Iteration, run_chunk

# Per-worker state, set up once by _init and reused for every chunk the worker runs.
_model: Model = None
_config: Config = None
_init_error: BaseException = None

PID_FILE = "office.pid"

def _init(run_dir: str, model_path: str, config: Config):
    # Ctrl-C reaches every process in the terminal's group. Leave it to the parent,
    # which stops the workers and their offices together.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    # Pool restarts a worker whose initializer raises, forever, so a setup failure would
    # hang the run. Hold the error instead and raise it from the first task.
    global _init_error
    try:
        _setup(run_dir, model_path, config)
    except Exception as e:
        _init_error = e

def _setup(run_dir: str, model_path: str, config: Config):
    global _model, _config
    workdir = Path(tempfile.mkdtemp(dir=run_dir))
    # Runs when the worker exits normally (pool.close + join): stops its office and
    # removes its files. Registered first so they go even if loading fails.
    Finalize(None, _shutdown, args=(workdir,), exitpriority=10)
    # Each worker opens its own copy, so instances don't contend for the file's lock
    # and no lock files are left next to the original.
    path = shutil.copy(model_path, workdir / Path(model_path).name)
    profile_dir = workdir / "office"
    profile_dir.mkdir()
    _model = Model(str(path))
    _model.load(isolated_dir=str(profile_dir))
    # Lets the parent stop this office if the worker is killed before _shutdown runs.
    (workdir / PID_FILE).write_text(str(_model.office_pid()))
    _config = config

def _shutdown(workdir: Path):
    try:
        if _model is not None and getattr(_model, "doc", None) is not None:
            pid = _model.office_pid()
            try:
                _model.close()
            except Exception:
                _kill(pid)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

def _run(chunk: Chunk) -> List[Iteration]:
    if _init_error is not None:
        raise RuntimeError("worker failed to start LibreOffice") from _init_error
    return run_chunk(_model, _config, chunk)

def _kill(pid):
    try:
        os.kill(int(pid), signal.SIGKILL)
    except (TypeError, ValueError, ProcessLookupError, PermissionError):
        pass

def _kill_offices(run_dir: str):
    """Stop offices whose workers were terminated before they could shut them down."""
    for pid_file in Path(run_dir).glob(f"*/{PID_FILE}"):
        _kill(pid_file.read_text())
    # A worker terminated while its office was starting never wrote a pid file. On
    # Linux, find those by their profile path, which lies under run_dir.
    proc = Path("/proc")
    if proc.is_dir():
        needle = run_dir.encode()
        for cmdline in proc.glob("[0-9]*/cmdline"):
            try:
                if needle in cmdline.read_bytes():
                    _kill(cmdline.parent.name)
            except OSError:
                pass

def run_parallel(model_path: str, config: Config, chunks: List[Chunk], jobs: int, nreps: int) -> List[Iteration]:
    jobs = min(jobs, len(chunks))
    run_dir = tempfile.mkdtemp(prefix="carl-")
    # spawn, not fork: a fresh interpreter per worker, with no inherited uno state.
    ctx = mp.get_context("spawn")
    pool = ctx.Pool(jobs, initializer=_init, initargs=(run_dir, model_path, config))
    results: List[Iteration] = []
    try:
        with tqdm(total=nreps) as bar:
            for chunk_results in pool.imap_unordered(_run, chunks):
                results.extend(chunk_results)
                bar.update(len(chunk_results))
        # close + join lets workers exit normally so their finalizers stop each office.
        pool.close()
        pool.join()
    except BaseException:
        # Error or Ctrl-C: don't wait for outstanding chunks. Terminated workers skip
        # their finalizers, so stop their offices from here.
        pool.terminate()
        pool.join()
        _kill_offices(run_dir)
        raise
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)
    results.sort(key=lambda it: it.i)
    return results
