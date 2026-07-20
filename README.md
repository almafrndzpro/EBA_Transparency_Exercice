# EBA Transparency Exercise — Benchmark pipeline

This repository is the data-processing pipeline behind a benchmark built on the
**EBA EU-wide Transparency Exercise**. It takes the raw files the EBA publishes
every year, cleans and consolidates them into a single 10-year database, and
prepares the tables used for analysis in Power BI.

It is published as an annex to my Master's thesis. Everything here runs on
**public EBA data**; no confidential information is included.

## What the project does

The EBA publishes, once a year, bank-by-bank prudential data (exposure, risk
weighted assets, capital, etc.) for the largest European banks. Each release
covers four quarters. The goal of this pipeline is to:

1. clean each yearly release with a reproducible Python process,
2. append it to a historical database that goes back to 2015,
3. harmonise bank names and code labels so a bank or an exposure class is never
   split into duplicates across the years,
4. produce the analytical tables (credit-risk base, other templates, BNP subset,
   risk-weight jumps) that feed the Power BI benchmark.

The full objective, data model and scope are documented in
[`documentation/guide.md`](documentation/guide.md).

## How to run it

The notebooks are written to run **straight after a clone**: they auto-detect the
project root, so there is no path to edit by hand.

```bash
git clone <this-repo>
cd EBA_transparency_exercice
pip install -r requirements.txt
```

Then open the notebooks in `code/` with Jupyter and run them in this order:

0. `Metadata_LEI_and_Dimensions.ipynb` — build the LEI and code dictionaries
1. `Restructurer.ipynb` — clean the current year
2. `Reconstruction_GigaBase_2015_2024.ipynb` — rebuild the history (only if needed)
3. `Controle_LEI_2015_2025_and_Fusion.ipynb` — control the LEIs and merge
4. `BNPP.ipynb`, `JUMP.ipynb`, `tr_oth.ipynb` — the side analyses

Each notebook explains what it does, cell by cell. If you prefer to point the
notebooks at another location, set the environment variable `EBA_PROJECT_DIR` to
the project folder and it takes priority over the auto-detection.

## The data (not included in the repository)

The raw EBA files and the consolidated databases are **too large for GitHub**
(several exceed the 100 MB file limit), so they are **not committed** here. The
repository ships with the code, the documentation, the small reference files (EBA
metadata and data dictionaries) and the generated figures.

To run the pipeline end to end, download the datasets from the EBA and place them
under `data/<year>/`, keeping the EBA file names (`tr_cre.csv`, `tr_oth.csv`,
`SDD.xlsx`, `Metadata.xlsx`):

> EBA EU-wide Transparency Exercise:
> https://www.eba.europa.eu/risk-and-data-analysis/risk-analysis/eu-wide-transparency-exercise

Running the notebooks then regenerates the consolidated databases and the analyses
in the `output/` folder.

## Repository layout

```
code/           the notebooks (the pipeline) + benchmark_visualisations.py
data/           reference EBA files (metadata, dictionaries); raw CSVs downloaded separately
output/         generated tables, dictionaries and figures
  figures/      the generated charts
  scripts/      helper scripts (fast reruns)
documentation/  the technical guide (guide.md)
```

## Requirements

Python 3.10+ with pandas, numpy, openpyxl (see `requirements.txt`).
