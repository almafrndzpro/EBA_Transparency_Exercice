"""Fast standalone reconstruction (usecols) used to (re)generate the historical
GigaBase quickly in constrained environments. The authoritative, documented
version is the notebook Reconstruction_GigaBase_2015_2024.ipynb; this produces
exactly the same file, just faster by reading only the needed columns."""
import pandas as pd, numpy as np, time
from pathlib import Path
import os
t = time.time()
BASE = Path(os.environ.get("EBA_PROJECT_DIR", "/sessions/peaceful-epic-sagan/mnt/EBA_transparency_exercice"))
DATA, OUT = BASE / "data", BASE / "output"
NEED = {'lei_code','lei','nsa','period','item','label','portfolio','country','country_rank','exposure','status','perf_status','nace_codes','amount'}
def usecol(c): return c.strip().strip('"').lower() in NEED
def load(path):
    for enc in ("utf-8", "latin1"):
        try: return pd.read_csv(path, encoding=enc, low_memory=False, usecols=usecol)
        except UnicodeDecodeError: continue
    raise ValueError(path)
def restruct(df, dic_path=None):
    df = df.copy(); df.columns = [c.strip().strip('"') for c in df.columns]
    df = df.rename(columns={"LEI_code":"LEI_Code","AMOUNT":"Amount","period":"Period"})
    if "Label" not in df.columns:
        dic = pd.read_excel(dic_path); dic.columns = [str(c).strip() for c in dic.columns]
        icol = [c for c in dic.columns if c.lower()=="item"][0]; lcol = [c for c in dic.columns if c.lower()=="label"][0]
        df["Label"] = df["Item"].map(dict(zip(dic[icol], dic[lcol])))
    if "NACE_codes" not in df.columns: df["NACE_codes"] = 0
    keep = ['LEI_Code','NSA','Period','Label','Portfolio','Country','Country_rank','Exposure','Status','Perf_Status','NACE_codes','Amount']
    df = df[keep]; lab = df["Label"].astype(str)
    df = df[lab.str.startswith("Risk exposure amount")|lab.str.startswith("Risk Exposure amount")|lab.str.startswith("Exposure value")]
    df["Label"] = np.where(df["Label"].str.startswith("Exposure value"),"EAD",np.where(df["Label"].str.lower().str.startswith("risk exposure amount"),"RWA",df["Label"]))
    df["Amount"] = pd.to_numeric(df["Amount"], errors="coerce")
    piv = df.pivot_table(index=['LEI_Code','NSA','Period','Portfolio','Country','Country_rank','Exposure','Status','Perf_Status','NACE_codes'], columns="Label", values="Amount").reset_index()
    piv.columns.name = None
    for c in ("EAD","RWA"):
        if c not in piv.columns: piv[c] = np.nan
    piv["RW"] = np.where((piv["EAD"].isnull())|(piv["RWA"].isnull())|(piv["EAD"]==0), np.nan, piv["RWA"]/piv["EAD"])
    piv["EAD"] = piv["EAD"].fillna(0); piv["RWA"] = piv["RWA"].fillna(0); piv["RW"] = piv["RW"].fillna(0)
    piv["Period"] = piv["Period"].astype(str)
    piv["Date"] = pd.to_datetime(piv["Period"], format="%Y%m") + pd.offsets.MonthEnd(0)
    piv["Identification"] = (piv["Period"]+'/'+piv["Portfolio"].astype(str)+'/'+piv["Country"].astype(str)+'/'+piv["Country_rank"].astype(str)+'/'+piv["Exposure"].astype(str)+'/'+piv["Status"].astype(str)+'/'+piv["Perf_Status"].astype(str)+'/'+piv["NACE_codes"].astype(str))
    piv = piv.drop(columns=["Period"])
    cols = ["Identification","Date"] + [c for c in piv.columns if c not in ("Identification","Date")]
    return piv[cols].sort_values("Date", ascending=False)
YF = [(2015,"2015/Credit risk.csv","2015/Data_dictionary.xlsx"),(2016,"2016/tr_cre.csv",None),(2017,"2017/tr_cre.csv",None),(2018,"2018/tr_cre.csv",None),(2019,"2019/tr_cre.csv",None),(2020,"2020/tr_cre.csv",None),(2020,"2020/tr_cre_2.csv",None),(2021,"2021/tr_cre.csv",None),(2022,"2022/tr_cre.csv",None),(2023,"2023/tr_cre.csv",None),(2024,"2024/tr_cre.csv",None)]
parts = []
for y, rel, dic in YF:
    p = restruct(load(DATA/rel), (DATA/dic) if dic else None)
    parts.append(p); print(y, len(p), "%.0fs" % (time.time()-t), flush=True)
giga = pd.concat(parts, ignore_index=True).drop_duplicates()
lei = pd.read_excel(DATA/"LEI_Code"/"LEI_Code_Dictionnary.xlsx")
lei["LEI_Code"] = lei["LEI_Code"].astype(str).str.strip()
giga["Name"] = giga["LEI_Code"].map(dict(zip(lei["LEI_Code"], lei["Name"]))).fillna(giga["LEI_Code"])
giga.to_csv(OUT/"GigaBasePowered_2015_2024.csv", index=False, encoding="utf-8")
print("SAVED", len(giga), "banks", giga["LEI_Code"].nunique(), "nameOK", round((giga['Name']!=giga['LEI_Code']).mean(),3), "%.0fs" % (time.time()-t), flush=True)
