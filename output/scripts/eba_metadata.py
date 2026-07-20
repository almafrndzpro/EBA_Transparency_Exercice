"""
Metadata parsing helpers for the EBA benchmark.

Everything here reads the yearly Metadata files (Metadata.xlsx / TR_Metadata.xlsx)
and turns them into two things:
  1. the universal LEI_Code -> Name dictionary (so every bank keeps ONE name),
  2. the dimension dictionary (Exposure, Portfolio, Country, ... code -> label).

The harmonisation rule I chose: for a given code (a LEI or an exposure code), the
reference label is the one from the MOST RECENT year in which that code appears.
That way a bank or an exposure class shows up under its current official name
across the whole 2015 -> 2025 history, instead of being split into several
slightly different labels.
"""
import re
import pandas as pd

# Where the bank list lives in each yearly Metadata file. The sheet was renamed
# a few times by the EBA, so I list every spelling I found.
BANK_FILES = {
    2015: ("2015/Metadata.xlsx",    ["List of Financial Institutions"]),
    2016: ("2016/Metadata.xlsx",    ["Banks"]),
    2017: ("2017/TR_Metadata.xlsx", ["Bank list"]),
    2018: ("2018/TR_Metadata.xlsx", ["Bank list"]),
    2019: ("2019/TR_Metadata.xlsx", ["Bank list"]),
    2020: ("2020/TR_Metadata.xlsx", ["Banks list", "Other Banks"]),
    2021: ("2021/TR_Metadata.xlsx", ["Banks list", "Other banks"]),
    2022: ("2022/TR_Metadata.xlsx", ["List of Institutions", "Other banks"]),
    2023: ("2023/TR_Metadata.xlsx", ["List of Institutions", "Other banks"]),
    2024: ("2024/TR_Metadata.xlsx", ["List of Institutions", "Other banks"]),
    2025: ("2025/TR_Metadata.xlsx", ["List of Institutions", "Other banks"]),
}

METADATA_FILE = {y: f for y, (f, _) in BANK_FILES.items()}

# Dimension sheets I want in the Power BI dictionary, with their code column name.
DIMENSIONS = {
    "Exposure":             "Exposure",
    "Portfolio":            "Portfolio",
    "Country":              "Country",
    "Status":               "Status",
    "Perf_status":          "Perf_Status",
    "NACE_codes":           "Nace_codes",
    "Accounting_portfolio": "Accounting_portfolio",
}


def _extract_banks(path, sheet):
    """Pull LEI_Code + Name out of one bank-list sheet (header row auto-detected)."""
    raw = pd.read_excel(path, sheet_name=sheet, header=None, dtype=str)
    for i in range(min(12, len(raw))):
        row = [str(x).strip().lower() for x in raw.iloc[i].tolist()]
        has_lei = any(re.fullmatch(r"lei[_ ]?code", c) for c in row)
        has_name = any(re.fullmatch(r"(bank[_ ]?)?name", c) for c in row)
        if has_lei and has_name:
            df = pd.read_excel(path, sheet_name=sheet, header=i, dtype=str)
            lc = [c for c in df.columns if re.fullmatch(r"lei[_ ]?code", str(c).strip(), re.I)][0]
            nc = [c for c in df.columns if re.fullmatch(r"(bank[_ ]?)?name", str(c).strip(), re.I)][0]
            sub = df[[lc, nc]].dropna()
            sub.columns = ["LEI_Code", "Name"]
            sub["LEI_Code"] = sub["LEI_Code"].str.strip()
            sub["Name"] = sub["Name"].str.strip()
            return sub[sub["LEI_Code"].str.match(r"^[A-Z0-9]{18,20}$", na=False)]
    return pd.DataFrame(columns=["LEI_Code", "Name"])


def banks_per_year(data_dir):
    """Return {year: DataFrame[LEI_Code, Name]} for every year."""
    out = {}
    for year, (rel, sheets) in BANK_FILES.items():
        parts = []
        xl = pd.ExcelFile(data_dir / rel)
        for s in sheets:
            if s in xl.sheet_names:
                parts.append(_extract_banks(data_dir / rel, s))
        if parts:
            out[year] = pd.concat(parts).drop_duplicates("LEI_Code")
    return out


def build_lei_dictionary(data_dir):
    """Universal LEI -> Name table. Canonical name = most recent year seen."""
    per_year = banks_per_year(data_dir)
    years = sorted(per_year)
    rows = {}
    for year in years:                      # oldest first, newest overwrites
        for _, r in per_year[year].iterrows():
            lei = r["LEI_Code"]
            rows.setdefault(lei, {"names": {}, "first": year, "last": year})
            rows[lei]["names"][year] = r["Name"]
            rows[lei]["last"] = year
            rows[lei]["first"] = min(rows[lei]["first"], year)

    records = []
    for lei, info in rows.items():
        names_by_year = info["names"]
        canonical = names_by_year[info["last"]]         # most recent name
        distinct = list(dict.fromkeys(names_by_year[y] for y in sorted(names_by_year)))
        records.append({
            "LEI_Code": lei,
            "Name": canonical,
            "First_Year": info["first"],
            "Last_Year": info["last"],
            "Name_changed": len(distinct) > 1,
            "All_Names": " | ".join(distinct),
        })
    return pd.DataFrame(records).sort_values("Name").reset_index(drop=True), per_year


def _extract_dimension_raw(raw, code_col):
    """From a sheet read with header=None, find the header row (which holds the
    code column and a 'Label' column) and return the code -> label mapping.

    I read the sheet without a header on purpose: the EBA puts a title banner on
    the first row(s) of the older files, so the real header is not always row 0.
    """
    for i in range(min(8, len(raw))):
        row = [str(x).strip() for x in raw.iloc[i].tolist()]
        low = [c.lower() for c in row]
        if code_col.lower() in low and "label" in low:
            ci, li = low.index(code_col.lower()), low.index("label")
            body = raw.iloc[i + 1:, [ci, li]].copy()
            body.columns = ["Code", "Label"]
            body["Code"] = body["Code"].astype(str).str.strip()
            body["Label"] = body["Label"].astype(str).str.strip()
            body = body[body["Code"].str.match(r"^\d+$", na=False)]
            return dict(zip(body["Code"], body["Label"]))
    return {}


def build_dimension_dictionary(data_dir):
    """Return (canonical_tables, change_log) for every dimension.

    Each file is opened once and all the dimension sheets are read together, then
    the canonical label of a code is the one from the most recent year it appears.
    """
    per_year = {sheet: {} for sheet in DIMENSIONS}
    for year, path in METADATA_FILE.items():
        xl = pd.ExcelFile(data_dir / path)
        wanted = [s for s in DIMENSIONS if s in xl.sheet_names]
        raws = pd.read_excel(data_dir / path, sheet_name=wanted, header=None, dtype=str)
        for sheet in wanted:
            m = _extract_dimension_raw(raws[sheet], DIMENSIONS[sheet])
            if m:
                per_year[sheet][year] = m

    canonical_tables = {}
    change_rows = []
    for sheet in DIMENSIONS:
        years = sorted(per_year[sheet])
        codes = sorted({c for m in per_year[sheet].values() for c in m}, key=int)
        table = []
        for c in codes:
            seen = [(y, per_year[sheet][y][c]) for y in years if c in per_year[sheet][y]]
            canonical = seen[-1][1]                       # most recent label
            distinct = list(dict.fromkeys(l for _, l in seen))
            table.append({"Code": int(c), "Label": canonical,
                          "Years_present": f"{seen[0][0]}-{seen[-1][0]}",
                          "Label_changed": len(distinct) > 1})
            if len(distinct) > 1:
                for y, l in seen:
                    change_rows.append({"Dimension": sheet, "Code": int(c),
                                        "Year": y, "Label": l})
        canonical_tables[sheet] = pd.DataFrame(table)
    return canonical_tables, pd.DataFrame(change_rows)
