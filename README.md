# Carl

Carl is a tool that runs Monte Carlo simulations on deterministic spreadsheet models for
sensitivity analysis.

Point it at a spreadsheet you already have, declare which cells are uncertain and which
cells you care about, and it resamples the inputs, recalculates the model, and streams
out every iteration. The model itself is never rewritten — the spreadsheet stays the
source of truth, and Carl drives it.

The spreadsheet engine currently uses [LibreOffice](https://www.libreoffice.org/), but I
would love to add more options or switch to something cleaner in the future.

![Histogram of simulation output rendered in the terminal](https://github.com/user-attachments/assets/6dab9db5-c0d1-4612-9f39-9cb72e23f94f)

## Installation

- Install [LibreOffice](https://www.libreoffice.org/)
- Clone and install this repo: `pip install -e .`
- Ensure that your Python environment has the `uno.py` and `unohelper.py` in it's `PATH`

If LibreOffice is not at `/usr/lib/libreoffice`, set `LIBREOFFICE_PATH` in a `.env` file
(see `.env.template`) to point at the install.

## Configuration

A config file declares the uncertain inputs and the outputs to capture. Ranges are
`Sheet!A1` style, and an output may be a single cell or a block.

```toml
name = "MC Example"

[[assumptions]]
name = "Assumption 1"
range = "Sheet1!A1"
distribution.name = "uniform"
distribution.kwargs = {low = 1, high = 5}

[[assumptions]]
name = "Assumption 2"
range = "Sheet1!A2"
distribution.name = "poisson"
distribution.kwargs = {lam = 2}

[[outputs]]
name = "Output 1"
range = "Sheet1!A3:C3"
```

`distribution.name` is dispatched directly to NumPy's random `Generator`, so any
distribution NumPy exposes works — `normal`, `uniform`, `poisson`, `lognormal`,
`triangular`, `binomial`, and the rest. `distribution.kwargs` is passed through
verbatim, so parameter names are NumPy's own.

## Usage

```
carl simulate [OPTIONS] MODEL_PATH

  -c, --config-path TEXT     config file (default: default.toml)
  -n, --nreps INTEGER        iterations to run (default: 1000)
  -f, --output-format TEXT   json or csv (default: json)
  -j, --jobs INTEGER         worker processes, each with its own LibreOffice (default: 1)
  -s, --seed INTEGER         random seed, for reproducible runs
```

With `-j`, iterations are split across worker processes, each running a private
LibreOffice instance on its own copy of the model. Startup costs a second or two per
worker, so it pays off on longer runs. A seeded run gives identical results for any
number of jobs.

Run the example simulation:

```bash
carl simulate -c ./examples/example.toml ./examples/example.ods -n 1000
```

Every iteration is emitted alongside the assumptions that produced it, so results stay
auditable — an outlier can always be traced back to the draw that caused it.

For analysis in a spreadsheet or dataframe, ask for CSV. Output cells are flattened into
`name.row.col` columns:

```bash
carl simulate -c ./examples/example.toml ./examples/example.ods -n 1000 -f csv > results.csv
```

Or pipe the JSON straight into a terminal histogram (I know this is ugly):

```bash
carl simulate -c ./examples/example.toml ./examples/example.ods -n 1000 \
  | jq -r '.[].outputs."Output 1"[0][0]' \
  | awk 'BEGIN {print "Output 1"} {print $0}' \
  | p9 plot -f - 'ggplot(df, aes(x="Output 1")) + geom_histogram()' \
  | timg -
```

## License

See `LICENSE`.
