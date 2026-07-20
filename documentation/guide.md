# EBA Transparency Benchmark — Technical guide

This document is the technical guide accompanying the benchmark built on the
European Banking Authority (EBA) EU-wide Transparency Exercise. It is provided as an
annex to my apprenticeship report and explains, step by step, how the raw data
published by the EBA is cleaned, consolidated and turned into the tables used for the
peer comparison, so that the whole processing chain can be understood and reproduced.

Compared with the previous version, the pipeline has been reorganised into clearly
separated notebooks; the file paths have been made portable so that the project runs
on any machine; automated consistency checks have been added; and a dedicated
notebook now allows the ten-year history to be rebuilt from the raw files.

> Scope note: this project was designed in 2025 and describes the EBA process as it
> worked then (each year, the current release is cleaned and appended to the
> consolidated historical file). The guide documents this 2025 workflow, which
> remains the reference even if the EBA changes its process afterwards.

---

## Objective and context

The point of this project is to **benchmark BNP Paribas against the other major
European banks using only public EBA data**. Because everyone (including the
supervisor) looks at the same Transparency Exercise, rebuilding it cleanly lets
us reduce the information gap with the regulator and get a clear, comparable view
of where BNP Paribas stands in terms of risk exposure, modelling approaches and
capital efficiency.

Concretely, the benchmark is built to answer a few questions:

- **Positioning** — where BNP Paribas sits versus peers on EAD, RWA and Risk
  Weight.
- **Business mix** — how exposure classes compare across banks (corporates,
  retail, sovereigns, institutions).
- **Information gap** — using exactly the same public data the ECB has.
- **Prudential discussions** — supporting those discussions with clear,
  comparable figures.
- **Market trends** — following structural moves such as AIRB to FIRB, the CRR3
  impacts, or the evolution of counterparty credit risk.

A few things worth knowing about the source data (they shape every design choice
in this pipeline):

- The data comes from the **EBA EU-wide Transparency Exercise**, public
  supervisory data mainly based on the COREP templates.
- It is **published once a year**, but each release contains several quarterly
  dates, and the file format and the labels **can change from one year to the
  next**. That instability is exactly why the pipeline re-checks and harmonises
  everything each year.
- The scope is roughly **120 major EU/EEA banking groups across 26 supervisory
  jurisdictions**, reported at the highest level of group consolidation, with all
  amounts in millions of euros.


The raw EBA files are processed in Python (this repository) and then fed into the
historical **GigaBase** framework (GigaBase for credit risk + TR_OTH for the
other templates); the charts and the analysis themselves are done in Power BI.

## 1. What this project does

Every year the EBA publishes its EU-wide Transparency Exercise. Each release
covers four quarters: the last two of the previous year and the first two of the
current year. For example the 2025 benchmark contains Q3 2024, Q4 2024, Q1 2025
and Q2 2025.

Our job is to take the raw files, clean them, and keep one big consolidated
database that goes all the way back to 2015. On top of that base we build the
Power BI benchmark. So every year the routine is the same:

1. clean the current year (for 2025: build `cre2025.csv`),
2. append it to the big historical file (`GigaBasePowered_2015_2024.csv`),
3. get the new big file (`GigaBasePowered_2015_2025.csv`),
4. refresh the side analyses (BNP subset, RW jumps, other templates).

Next year you just shift everything by one: clean 2026, append it to
`GigaBasePowered_2015_2025.csv`, and so on.

---

## 2. Folder structure

```
EBA_transparency_exercice/
├── code/                  the notebooks (the actual pipeline)
│   ├── Metadata_LEI_and_Dimensions.ipynb
│   ├── Restructurer.ipynb
│   ├── Reconstruction_GigaBase_2015_2024.ipynb
│   ├── Controle_LEI_2015_2025_and_Fusion.ipynb
│   ├── BNPP.ipynb
│   ├── JUMP.ipynb
│   ├── tr_oth.ipynb
│   └── benchmark_visualisations.py   the figures for the report
├── data/                  the raw EBA files, one folder per year
│   ├── 2015/ ... 2025/    each year holds tr_cre / tr_oth / SDD / Metadata
│   └── LEI_Code/          the bank-name reference files (built in step 0)
├── output/                everything the notebooks produce
│   ├── figures/           the generated charts
│   └── scripts/           helper scripts (fast reruns)
└── documentation/
    └── guide.md           this file
```

### About the paths (read this once)

There are no hard-coded paths to edit. Every notebook starts with the same
configuration cell that **auto-detects the project root**: it looks, from wherever
the notebook runs, for the folder that contains both a `data/` and a `code/`
sub-folder. In practice, this means the project runs straight after a `git clone`,
with nothing to change.

If you ever need to point the notebooks at another location, set the environment
variable `EBA_PROJECT_DIR` to the project folder; it takes priority over the
auto-detection. Everything else (`data/`, `output/`) is derived from that single
root, so you never have to touch paths in the middle of a notebook.

---

## 3. Step 1 — Download the data

Once the EBA release is online (the date is usually announced, do not hesitate to
search for it), download the full dataset. The four CSV files are the important
ones, but I really recommend downloading everything, including the SDD data
dictionary.

Save the files under `data/<year>/`, keeping the EBA names:

- `tr_cre.csv` — credit risk (this is the main file),
- `tr_oth.csv` — the other templates,
- `SDD.xlsx` — the data dictionary,
- `Metadata.xlsx` / `TR_Metadata.xlsx` — the metadata (bank list + all the code
  dimensions). This is the file that gives the bank names, so do download it.

Small heads-up from experience: some years ship the credit-risk file in two
parts (2020 did), and older files are sometimes latin-1 encoded instead of
utf-8. The notebooks already handle both cases, so do not worry about it.

---

## 4. Step 2 — Rebuild the history (only if you have to)

Normally the file `GigaBasePowered_2015_2024.csv` already exists and you skip
straight to step 3. But if it is missing (lost file, or you are starting over
from only the raw yearly files, which is exactly what happened to me), run:

**`Reconstruction_GigaBase_2015_2024.ipynb`**

It applies the exact same cleaning as `Restructurer.ipynb` to every year from
2015 to 2024 and stacks the results into one historical base. A few notes:

- 2015 is a special year: its file has no `Label` column, only `Item` codes, so
  the notebook rebuilds the labels from that year's data dictionary,
- the EBA quarters tile perfectly across years, so there is no real overlap, but
  the notebook still drops exact duplicates as a safety net,
- the raw files never contain the bank name, only the LEI code, so this is where
  the name reference matters (see the next section).

Output: `output/GigaBasePowered_2015_2024.csv`.

---

## 5. Step 0 — Build the dictionaries from the Metadata

**`Metadata_LEI_and_Dimensions.ipynb`**

Run this first, before anything else. It reads the yearly Metadata files and
produces the reference tables the pipeline relies on:

- `data/LEI_Code/LEI_Code_Dictionnary.xlsx` — the "universal" `LEI_Code -> Name`
  table, one single name per bank across the whole history,
- `data/LEI_Code/LEI_Code_2025.xlsx` — the current-year `LEI_Code` + `Name` list,
  used by the fusion control,
- `output/Dictionnary.xlsx` — the code dictionary for Power BI (`Exposure`,
  `Portfolio`, `Country`, `Status`, `Perf_status`, `NACE_codes`,
  `Accounting_portfolio`) plus a `Label_changes_log` sheet.

**Why the names need harmonising.** Banks are identified by their `LEI_Code`, but
for Power BI we want readable names, and those are not in the raw credit files.
The name only lives in the Metadata bank list. The catch is that the spelling
moves around: over 2015 -> 2025 more than a hundred LEIs have a name written
differently from one year to the next (accents, capitalisation, "SpA" vs
"S.p.A.", plus a few real renamings like Medifin Holding -> MDB Group). If I keep
every spelling, the same bank splits into duplicate lines in the benchmark.

**My rule.** I keep one name per LEI: the one from the most recent year the bank
appears. The LEI code is the stable identifier so I never change it, I only pick
a display name, and the most recent one is how the bank is officially known
today. The full name history is kept in the `All_Names` column so the choice is
transparent and reversible.

**The labels also move, not just the names.** The same happens with a few
exposure classes. Codes 501 and 502 gained "and ADC exposure" in 2025 (CRR3
wording), and codes 710 to 713 were briefly prefixed with "Secured - " in 2023.
The numeric code never changes, so the figures stay comparable; I only keep the
most recent label for display and log every change in `Label_changes_log`.

If the Metadata files are missing, the downstream notebooks still run by falling
back to the `LEI_Code` as the name, but you lose the readable names, so it is
really worth running this step.

---

## 6. Step 3 — Clean the current year

**`Restructurer.ipynb`**

This is the heart of the cleaning. Set the year at the top (`YEAR = 2025`) and
run it. It takes the raw credit-risk file and:

- keeps only the EAD (exposure value) and RWA (risk exposure amount) lines,
- pivots them into two clean columns,
- computes `RW = RWA / EAD` (protected against divide-by-zero),
- adds a proper `Date` column and a unique `Identification` key.

The columns you end up with are: `Identification`, `Date`, `LEI_Code`, `NSA`,
`Portfolio`, `Country`, `Country_rank`, `Exposure`, `Status`, `Perf_Status`,
`NACE_codes`, `EAD`, `RWA`, `RW`.

Output: `output/cre2025.csv`.

---

## 7. Step 4 — Control the LEIs and merge

**`Controle_LEI_2015_2025_and_Fusion.ipynb`**

Two things happen here, and I strongly recommend reading the notebook itself
because it explains each cell.

First the **control**. Run sections 1 to 8. This produces
`output/Controle_LEI_2015_2025.xlsx` with three tabs:

- `Nouveaux_LEI_2025` — brand new LEI codes. A new bank may have joined the EBA,
  this is where you will see it.
- `LEI_nom_diff_hist_vs_2025` — same LEI but a different name between our
  universal file and the current year.
- `CRE2025_sans_Name` — lines that ended up without a name. You will often get
  some, do not panic, it is usually the catch-all LEI for "all other banks".

Open the file and check it. If everything looks fine, jump to section 9. If you
found problems, adapt **section 8.bis** (the corrections cell) to fix them, then
continue.

Then the **fusion** (section 9): the historical base and the current year are
concatenated, the `Identification` key is rebuilt, exact duplicates are dropped,
and the new big file is saved. Section 10 runs the consistency checks (EAD, RWA,
RW and row counts before and after) so you can confirm nothing was lost.

Output: `output/GigaBasePowered_2015_2025.csv`.

---

## 8. Step 5 — BNP Paribas subset

**`BNPP.ipynb`**

A short one. It loads the big file and keeps only the BNP Paribas rows (matched
both by name and by LEI code, so it is robust), cleans the numeric columns, and
saves them.

Output: `output/BNPP.csv`.

---

## 9. Step 6 — RW jumps (anomaly detection)

**`JUMP.ipynb`**

This is an analytical check, not a regulatory calculation. It measures how the
Risk Weight (RW) of each bank moves between two consecutive quarters, to flag
abnormal jumps (model changes, perimeter effects, data-quality issues). Never
use this file to aggregate exposures or RWA.

Output: `output/JUMP_2025.xlsx`, with four tabs: `Jump by Group`, `Jump Total`,
`MIN JUMP`, `MAX JUMP`.

---

## 10. Step 7 — Other templates

**`tr_oth.ipynb`**

This cleans and stacks the "other templates" files (`tr_oth.csv`) across all the
years: own funds, ratios, P&L, and so on. The one subtle step is the `Sheet`
column, which is not always filled in. The notebook recovers the missing values
using the SDD dictionary (`Label -> Template`). At the end it reformats the
`Amount` column to match the decimal style Power BI expects.

Output: `output/tr_oth_global.csv`.

---

## 11. The data dictionary (SDD)

The SDD file (`SDD.xlsx`, sometimes called the data dictionary) is a reference
table that translates the numeric codes in the dataset into readable labels:
exposure classes, portfolios, countries, statuses, NACE codes. It is essential
for building readable slicers and labels in Power BI, because the main dataset
only stores codes.

It contains no figures and should not be modified unless the EBA changes its
coding structure. In this project it is used in two places: to recover the
`Sheet` column in `tr_oth.ipynb`, and to rebuild the 2015 labels in the
reconstruction notebook.

---

## 11.bis Data model (what the final files contain)

This section documents the two files the benchmark ultimately relies on, so
anyone can pick them up and understand every column. They connect to each other
through three keys.

### Credit-risk base — `GigaBasePowered_2015_2025.csv`

One row is EAD / RWA / RW for a given `bank x quarter x approach x country x
exposure class`.

| Column | Type | What it represents |
|---|---|---|
| `Identification` | Key | Composite key encoding the 8 dimensions of the row (period / portfolio / country / country_rank / exposure / status / perf_status / NACE), e.g. `202506/1/9/1/303/0/0/0` |
| `Date` | Date | End-of-quarter reporting date |
| `LEI_Code` | ID | Legal Entity Identifier, the 20-character bank id (ISO 17442). Join key with the Other Templates |
| `NSA` | Dim | Country of the supervisory authority (2-letter ISO), i.e. which national regulator oversees the bank |
| `Portfolio` | Dim | Regulatory approach: `1` = SA (standardised), `2` = IRB (internal models) |
| `Country` | Dim | EBA numeric code of the counterparty country (`0` = no geographic breakdown) |
| `Country_rank` | Dim | Rank of the counterparty country by EAD for that bank (`1` = largest, `0` = unranked) |
| `Exposure` | Dim | EBA/CRR exposure class code, e.g. `303` = Corporates, `404` = Retail |
| `Status` | Dim | Credit performance: `0` = Performing, `2` = Non-Performing (NPE) |
| `Perf_Status` | Dim | Performing / non-performing detail used in the composite key |
| `EAD` | Metric | Exposure At Default (M EUR), the core credit-risk sizing metric |
| `RWA` | Metric | Risk-Weighted Assets (M EUR), which drive the capital requirement |
| `RW` | Metric | Risk Weight = RWA / EAD, the capital-intensity ratio |
| `Name` | Ref | Official bank name (the harmonised one, see section 5) |


### Other templates — `tr_oth_global.csv`

A "long" file: one row is one indicator (capital, P&L, balance sheet, leverage,
RWA OV1) for one bank at one date.

| Column | Type | What it represents |
|---|---|---|
| `LEI_Code` | ID | Same identifier as in the credit-risk file (primary join key) |
| `NSA` | Dim | Supervisory country code (secondary join key / filter) |
| `Period` | Date | Reporting period in `YYYYMM`, maps to `Date` in credit risk (e.g. `202409` → `2024-09-30`) |
| `Sheet` | Dim | EBA template the row belongs to (Capital, P&L, Assets, Liabilities, Leverage, RWA OV1) |
| `Item` | ID | EBA numeric code of a specific template line (used with `Sheet`) |
| `Label` | Ref | Official EBA text label for the `Item` |
| `Amount` | Metric | Value in M EUR (can be negative for deductions) |
| `ASSETS_FV`, `ASSETS_Stages`, `Exposure`, `n_quarters`, `Fin_end_year` | Dim | IFRS 9 fair-value category, impairment stage, instrument type, quarter within the fiscal year, and fiscal year-end indicator |
| `Row` / `Column` | Tech | Position in the original EBA template grid (reconciliation only) |


### How the two files join, and the full scope

The credit-risk base and the other templates connect through `LEI_Code` (primary
key, one bank across all indicators), `NSA` (secondary key / jurisdiction
filter), and `Period ↔ Date` (temporal key, `YYYYMM` maps to the end-of-quarter
date). Together they cover the ~120 European banking groups (plus one anonymous
"All other banks" aggregate), 26 supervisory jurisdictions, up to 70 counterparty
countries (credit risk only), all in millions of euros at group-level
consolidation.


## 12. Recap — the order to run things

For a normal year (history already exists):

0. `Metadata_LEI_and_Dimensions.ipynb` → the LEI and code dictionaries
1. `Restructurer.ipynb` (set the year) → `cre<year>.csv`
2. `Controle_LEI_..._and_Fusion.ipynb` → control file, then the new big file
3. `BNPP.ipynb` → `BNPP.csv`
4. `JUMP.ipynb` → `JUMP_<year>.xlsx`
5. `tr_oth.ipynb` → `tr_oth_global.csv`

If you also need to rebuild the history, run
`Reconstruction_GigaBase_2015_2024.ipynb` after step 0 and before step 2.

That's it. Take your time on the LEI control, that is where mistakes hide. Good
luck, and feel free to keep improving this guide for whoever comes after you.
