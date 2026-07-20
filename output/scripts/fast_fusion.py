"""Fast standalone fusion + LEI control, mirroring
Controle_LEI_2015_2025_and_Fusion.ipynb, used to regenerate outputs quickly."""
import pandas as pd, os
from pathlib import Path
BASE = Path(os.environ.get("EBA_PROJECT_DIR", "/sessions/peaceful-epic-sagan/mnt/EBA_transparency_exercice"))
DATA, OUT = BASE / "data", BASE / "output"

giga = pd.read_csv(OUT/"GigaBasePowered_2015_2024.csv", low_memory=False)
cre  = pd.read_csv(OUT/"cre2025.csv", low_memory=False)
for d in (giga, cre):
    d["LEI_Code"] = d["LEI_Code"].astype(str).str.strip()
    if "Name" in d.columns: d["Name"] = d["Name"].astype(str).str.strip()

lei_hist = pd.read_excel(DATA/"LEI_Code"/"LEI_Code_Dictionnary.xlsx")
lei_hist["LEI_Code"] = lei_hist["LEI_Code"].astype(str).str.strip()
lei_hist["Name"] = lei_hist["Name"].astype(str).str.strip()
lei_2025 = pd.read_excel(DATA/"LEI_Code"/"LEI_Code_2025.xlsx")
lei_2025["LEI_Code"] = lei_2025["LEI_Code"].astype(str).str.strip()
lei_2025["Name"] = lei_2025["Name"].astype(str).str.strip()

map_2025 = lei_2025[["LEI_Code","Name"]].drop_duplicates()
cre_avec_name = cre.merge(map_2025, on="LEI_Code", how="left")
cre_avec_name["Name"] = cre_avec_name["Name"].fillna(cre_avec_name["LEI_Code"])

# Control
lei_hist_set = set(lei_hist["LEI_Code"]); lei_2025_set = set(cre["LEI_Code"])
nouveaux = sorted(lei_2025_set - lei_hist_set)
nouveaux_details = cre_avec_name[cre_avec_name["LEI_Code"].isin(nouveaux)].drop_duplicates().sort_values(["LEI_Code","Date"])
map_hist = lei_hist[["LEI_Code","Name"]].drop_duplicates()
cmp = map_hist.merge(map_2025, on="LEI_Code", how="inner", suffixes=("_hist","_2025"))
name_changes = cmp[cmp["Name_hist"] != cmp["Name_2025"]].copy()
sans_name = cre_avec_name[cre_avec_name["Name"].isna() | (cre_avec_name["Name"]==cre_avec_name["LEI_Code"])].copy()
with pd.ExcelWriter(OUT/"Controle_LEI_2015_2025.xlsx") as w:
    nouveaux_details.to_excel(w, sheet_name="Nouveaux_LEI_2025", index=False)
    name_changes.to_excel(w, sheet_name="LEI_nom_diff_hist_vs_2025", index=False)
    sans_name.to_excel(w, sheet_name="CRE2025_sans_Name", index=False)
print("Control: new LEI", len(nouveaux), "| name diffs", len(name_changes), "| lines w/o name", len(sans_name))

# 8bis corrections
fix = name_changes[["LEI_Code","Name_hist"]].drop_duplicates().rename(columns={"Name_hist":"Name_corrige"})
cre_corrige = cre_avec_name.merge(fix, on="LEI_Code", how="left")
cre_corrige["Name"] = cre_corrige["Name_corrige"].fillna(cre_corrige["Name"])
cre_corrige = cre_corrige.drop(columns=["Name_corrige"])
cre_corrige.loc[cre_corrige["LEI_Code"]=="XXXXXXXXXXXXXXXXXXXX","Name"] = "All other banks"

# Fusion
alld = pd.concat([giga, cre_corrige], ignore_index=True)
alld["Date"] = pd.to_datetime(alld["Date"])
alld["YearMonth"] = alld["Date"].dt.strftime("%Y%m")
alld["NACE_codes"] = alld["NACE_codes"].fillna(0).astype(float).astype(int).astype(str) if "NACE_codes" in alld.columns else "0"
alld["Identification"] = (alld["YearMonth"]+"/"+alld["Portfolio"].astype(str)+"/"+alld["Country"].astype(str)+"/"+alld["Country_rank"].astype(str)+"/"+alld["Exposure"].astype(str)+"/"+alld["Status"].astype(str)+"/"+alld["Perf_Status"].astype(str)+"/"+alld["NACE_codes"].astype(str))
alld = alld.drop(columns=["YearMonth"])
cols = ["Identification","Date"] + [c for c in alld.columns if c not in ("Identification","Date")]
alld = alld[cols].drop_duplicates()
alld.to_csv(OUT/"GigaBasePowered_2015_2025.csv", index=False, encoding="utf-8")
ead, rwa = pd.to_numeric(alld["EAD"],errors="coerce").sum(), pd.to_numeric(alld["RWA"],errors="coerce").sum()
print("SAVED GigaBase 2015-2025:", len(alld), "rows | global RW", round(rwa/ead,4),
      "| names OK", round((alld['Name']!=alld['LEI_Code']).mean(),3))
