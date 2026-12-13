# model-drift-monitor

[![CI](https://github.com/FernandoCarrionOre/model-drift-monitor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/FernandoCarrionOre/model-drift-monitor/actions/workflows/ci.yml)

A small Python command line tool that checks whether new data still looks like the data a model
was trained on.

It compares a **reference** CSV (training data) with a **current** CSV (new data), measures the
drift of each feature with the Population Stability Index (PSI), and writes a Markdown report and
a PNG bar chart. The exit code tells a script or a pipeline whether there is significant drift.

All data in this repository is synthetic.

- **Release:** [v1.0.0](https://github.com/FernandoCarrionOre/model-drift-monitor/releases/tag/v1.0.0)
- **Presentation:** [presentation.pptx](presentation.pptx)

## What PSI is

PSI measures how much the distribution of a feature has changed. The values are grouped into bins,
and the share of rows in each bin is compared between the two files:

```
PSI = sum over all bins of (current% - reference%) * ln(current% / reference%)
```

PSI is 0 when both distributions are the same, and it grows as they move apart.

For example, if a feature goes from a 50/50 split to 80/20:

```
(0.8 - 0.5) * ln(0.8 / 0.5) + (0.2 - 0.5) * ln(0.2 / 0.5) = 0.416  ->  significant
```

### Thresholds

| PSI | Status |
|---|---|
| below 0.10 | stable |
| 0.10 to below 0.25 | moderate |
| 0.25 or more | significant |

These are the defaults. They can be changed in the config file.

### Exit codes

| Code | Meaning |
|---|---|
| 0 | No significant drift. Moderate drift also returns 0, but the report shows it. |
| 1 | At least one feature has significant drift. |
| 2 | Tool error, such as a missing file, an invalid config or text in a numeric column. |

## Key features

- **Numeric features:** quantile bins built from the reference data only. The first and last bins
  are open-ended, so new extreme values are still counted.
- **Very common values:** a value that fills more than one bin's share of the rows gets its own
  bin. Otherwise a column that is 95% ones would end up in a single bin and hide drift.
- **Empty bins:** every share has a minimum of 0.0001, which avoids `ln(0)` and division by zero.
- **Unseen categories:** counted together in one extra bin and named in the report.
- **Missing values:** counted in their own bin, so a rise in missing data shows up as drift.
- **Config checks:** unknown settings, repeated features and invalid thresholds are rejected with
  a clear message.

## Project structure

```
.github/workflows/ci.yml    CI and release workflow
config.example.yaml         config for the sample data
pyproject.toml              package metadata, ruff and pytest settings
requirements.txt            exact versions used for development and CI
DEBUG_LOG.md                real errors and how they were fixed
presentation.pptx           slides about the project
sample_data/                three synthetic CSV files, 1,000 rows each
scripts/generate_data.py    recreates the sample data with a fixed seed
src/model_drift_monitor/
    cli.py                  arguments, CSV loading, exit codes
    config.py               loads and checks the YAML config
    psi.py                  bins, PSI and status per feature
    report.py               Markdown report and PNG chart
    errors.py               error type for problems the user can fix
tests/                      pytest tests
```

## Setup

You need Python 3.12 or newer.

```
git clone https://github.com/FernandoCarrionOre/model-drift-monitor.git
cd model-drift-monitor
python -m venv .venv
```

Activate the virtual environment:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```bash
# Linux or macOS
source .venv/bin/activate
```

Install the dependencies and the tool:

```
python -m pip install -r requirements.txt
python -m pip install -e .
```

## Run it with the sample data

Without drift (exit code 0):

```
model-drift-monitor --reference sample_data/reference.csv --current sample_data/current_no_drift.csv --config config.example.yaml --output-dir reports/no_drift
```

With drift (exit code 1):

```
model-drift-monitor --reference sample_data/reference.csv --current sample_data/current_drift.csv --config config.example.yaml --output-dir reports/drift
```

The second command prints:

```
significant  2.1340  region
significant  0.9530  income
moderate     0.2335  age
stable       0.0140  tenure_months
stable       0.0065  plan_type
```

Each run writes `drift_report.md` and `psi_chart.png` to the output folder, which is `reports` by
default. To see the exit code, run `echo $LASTEXITCODE` in PowerShell or `echo $?` in bash.

To recreate the sample files:

```
python scripts/generate_data.py
```

### Config

```yaml
numeric_features: [age, income, tenure_months]
categorical_features: [region, plan_type]
bins: 10                 # optional, default 10
thresholds:              # optional, defaults shown
  moderate: 0.10
  significant: 0.25
```

Columns that are not in the config are ignored.

## Run the tests

```
pytest
ruff check .
ruff format --check .
```

`pytest` also measures coverage and fails below 80%. At the time of writing there are 63 tests
and coverage is 99%.

## CI and CD

Both jobs are in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

**CI (`test` job)** runs on pushes to `main`, on tags that start with `v` and on pull requests. It
uses Ubuntu with Python 3.12 and 3.13, and it:

1. runs `ruff check`, `ruff format --check` and `pytest` with the 80% coverage minimum
2. runs the tool on `current_no_drift.csv`, which must exit with 0
3. runs the tool on `current_drift.csv`, which must exit with 1
4. uploads the reports and charts as artifacts

**CD (`release` job)** runs only on tags that start with `v`, and only if the `test` job passes on
both Python versions. It checks that the tag matches the version in `pyproject.toml`, builds the
package and publishes a GitHub Release with the built files. Only this job has write access to the
repository.

### Publish a release

1. Set `version` in `pyproject.toml`, then commit and push to `main`.
2. Create and push a tag with the same version. For version 1.0.0:

   ```
   git tag v1.0.0
   git push origin v1.0.0
   ```

Version 1.0.0 was published this way. The `release` job passed and created the
[v1.0.0 release](https://github.com/FernandoCarrionOre/model-drift-monitor/releases/tag/v1.0.0)
with the `.whl` and `.tar.gz` files.

## How the LLM agent was used

This project was built with **Claude Opus 5.5** (`claude-opus-5-5`) in **Claude Code**. The agent
wrote the code, tests, workflow, debug log and this README, and ran the checks. The author set the
requirements, asked for a plan before any code, asked to see the workflow and file list before the
first commit, and found that one reported fix was not complete.

Summary of the core prompts, in order:

1. **Build the tool.** Compare two CSV files with PSI, with fixed thresholds, exit codes, outputs,
   project layout and a coverage minimum. Show a plan first. After approval, implement it, run ruff
   and pytest, try unusual inputs by hand and fix what fails. Keep the code simple enough to
   explain, and log only real errors.
2. **Change the plan.** Keep three small synthetic CSV files in `sample_data/`, because the
   assignment requires sample input files. The first plan left them out of git. Then implement it.
3. **Add CI/CD and publish.** Create the workflow with a Python matrix, both sample runs and a
   release job for tags. Set the version to 1.0.0. Show the workflow and the file list before
   committing.
4. **Fix the chart.** The threshold lines still crossed two labels after the agent had reported
   this as fixed. Regenerate the image, check the image itself and record the incomplete fix in the
   debug log. Then commit and push.
5. **Write this README.** State only things that really happened.

## Problem-solving process

The tests passed on the first run, but that did not mean the tool was free of errors. The problems
below were found by running the tool by hand with 34 unusual inputs and by looking at the output.
Where possible, a test was added that failed before the fix and passed after it. The details are in
[DEBUG_LOG.md](DEBUG_LOG.md).

| Problem | How it was found | Fix |
|---|---|---|
| Non-English column names crashed the tool on Windows, with exit code 2 | Running it by hand | Characters the console cannot show are printed as codes |
| A 400-digit integer gave an error that did not name the file or column | Running it by hand | The error is handled and names both |
| Threshold lines crossed the chart labels | Looking at the chart | White background behind the labels, which **was not a complete fix** |
| The lines still crossed two labels | The author checked the chart again | Labels moved to a column outside the plot, plus a test that measures the overlap |
| The new chart test failed although the chart was correct | Running pytest | The test now applies the layout before it measures positions |

The main lesson came from the chart: the first fix was reported as done after only a quick look at
the image, and no test covered it.

## Known limits

- PSI can be high by chance when a file has few rows. The report shows the row counts, but the tool
  does not block small files.
- PSI shows that a distribution changed. It does not show why, or whether the model got worse.
- Each feature is checked on its own, so a change only in the relation between features is missed.
- CSV files must use commas and UTF-8.
- Text such as `NA`, `None` or `null` is read as a missing value, even if it is a real category.
- If a CSV has two columns with the same name, only the first one is used.
- Chinese and Japanese column names appear as boxes in the chart. They are correct in the report.
- A new run overwrites the report and chart in the same output folder.
