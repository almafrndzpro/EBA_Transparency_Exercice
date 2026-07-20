"""
Benchmark visualisations — reproduction Python des vues Power BI.

Ce script reconstruit, à partir de la GigaBase consolidée, les visualisations du
benchmark EBA en appliquant exactement les mêmes filtres que le rapport Power BI.

Filtres (identiques au rapport) :
  - Status = 0            (expositions performantes)
  - Country_rank = 0      (total, sans ventilation géographique)
  - NACE_codes = 0        (sans ventilation sectorielle)
  - Approach : SA (Portfolio=1) et/ou IRB (Portfolio=2)  [codes EBA officiels]
  - Exposure : classes « parents » (EXPO_TOTAL), 606 (Equity) exclu
  - Groupe de pairs : les TOP 15 banques par EAD total (IRB+SA). Toutes les
    comparaisons portent sur ce groupe. La médiane de référence est celle du
    TOP 10 (comme dans le rapport).

Calé sur les captures de la présentation (BNP T1 2025 : EAD = 1 714 311 M€,
RWA = 562 668 M€ ; médiane RW IRB des pairs = 25,3 %). Montants affichés en
milliards d'euros (Md€). Figures enregistrées dans output/figures/.
"""
import os
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def find_project_dir():
    env = os.environ.get("EBA_PROJECT_DIR")
    if env:
        return Path(env)
    for base in [Path.cwd(), *Path.cwd().parents]:
        if (base / "data").exists() and (base / "code").exists():
            return base
    return Path.cwd().parent


PROJECT_DIR = find_project_dir()
GIGA = PROJECT_DIR / "output" / "GigaBasePowered_2015_2025.csv"
DICT = PROJECT_DIR / "output" / "Dictionnary.xlsx"
FIG_DIR = PROJECT_DIR / "output" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

QUARTER = "2025-03-31"          # T1 2025
PREV_QUARTER = "2024-12-31"     # T4 2024
TOP_PEERS = 15                  # groupe de pairs = Top 15 par EAD total
TOP_MEDIAN = 10                 # médiane de référence = Top 10 (comme le rapport)

SA, IRB = 1, 2
EXPO_TOTAL = [103, 104, 105, 106, 107, 203, 303, 404, 501,
              601, 602, 603, 604, 605, 607, 608, 800]
GROUP_MAP = {103: "Souverains", 104: "Souverains", 105: "Souverains",
             106: "Souverains", 107: "Souverains", 203: "Institutions",
             303: "Entreprises", 404: "Détail", 501: "Autres", 601: "Autres",
             602: "Autres", 603: "Autres", 604: "Autres", 605: "Autres",
             607: "Autres", 608: "Autres", 800: "Autres"}
GROUP_ORDER = ["Souverains", "Institutions", "Entreprises", "Détail"]
BNP_LEI = "R0MUWSFPU8MPRO8K5P83"
ALL_OTHER = "All other banks"
GREEN, RED, GREY, BLUE = "#5a9e2f", "#b13a2e", "#9aa0a6", "#1f6f8b"

# Noms courts pour des graphiques lisibles.
SHORT = {
    "Groupe Crédit Agricole": "Crédit Agricole", "BNP Paribas": "BNP Paribas",
    "Banco Santander, S.A.": "Santander", "Groupe BPCE": "BPCE",
    "ING Groep N.V.": "ING", "Société générale S.A.": "Société Générale",
    "Confédération Nationale du Crédit Mutuel": "Crédit Mutuel",
    "DEUTSCHE BANK AKTIENGESELLSCHAFT": "Deutsche Bank",
    "Banco Bilbao Vizcaya Argentaria, S.A.": "BBVA",
    "UNICREDIT, SOCIETA' PER AZIONI": "UniCredit",
    "Intesa Sanpaolo S.p.A.": "Intesa Sanpaolo", "CaixaBank, S.A.": "CaixaBank",
    "DZ BANK AG Deutsche Zentral-Genossenschaftsbank, Frankfurt am Main": "DZ Bank",
    "COMMERZBANK Aktiengesellschaft": "Commerzbank", "Nordea Bank Abp": "Nordea",
}
def short(n): return SHORT.get(n, n)


def load_base():
    cols = ["Date", "LEI_Code", "Name", "Portfolio", "Country", "Country_rank",
            "Exposure", "Status", "NACE_codes", "EAD", "RWA"]
    df = pd.read_csv(GIGA, usecols=cols, low_memory=False)
    df["day"] = df["Date"].astype(str).str[:10]
    for c in ("Portfolio", "Country", "Country_rank", "Exposure", "Status",
              "NACE_codes", "EAD", "RWA"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def country_labels():
    c = pd.read_excel(DICT, sheet_name="Country")
    return dict(zip(c["Code"], c["Label"]))


def peer_table(df, quarter, approaches=(SA, IRB), names=None, drop_all_other=True):
    m = ((df["day"] == quarter) & (df["Status"] == 0) & (df["Country_rank"] == 0)
         & (df["NACE_codes"] == 0) & (df["Portfolio"].isin(approaches))
         & (df["Exposure"].isin(EXPO_TOTAL)))
    g = (df[m].groupby("Name", as_index=False)
              .agg(EAD=("EAD", "sum"), RWA=("RWA", "sum")))
    if drop_all_other:
        g = g[g["Name"] != ALL_OTHER]
    if names is not None:
        g = g[g["Name"].isin(names)]
    g["RW"] = np.where(g["EAD"] > 0, g["RWA"] / g["EAD"], np.nan)
    return g.sort_values("EAD", ascending=False).reset_index(drop=True)


def _save(fname):
    plt.tight_layout(); plt.savefig(FIG_DIR / fname, dpi=150); plt.close()


def fig_ranking(g, value, title, fname):
    d = g.sort_values(value, ascending=False).iloc[::-1]
    colors = [GREEN if n == "BNP Paribas" else RED for n in d["Name"]]
    plt.figure(figsize=(9, 6))
    plt.barh([short(n) for n in d["Name"]], d[value] / 1000, color=colors)
    plt.xlabel(f"{value} (Md€)"); plt.title(title)
    for y, v in enumerate(d[value] / 1000):
        plt.text(v, y, f" {v:,.0f}", va="center", fontsize=8)
    _save(fname)


def fig_rw_vs_median(g, median_value, title, fname):
    d = g.sort_values("RW")
    colors = [GREEN if rw <= median_value else RED for rw in d["RW"]]
    plt.figure(figsize=(9, 6))
    plt.barh([short(n) for n in d["Name"]], d["RW"] * 100, color=colors)
    plt.axvline(median_value * 100, color="black", ls="--", lw=1.2)
    plt.title(f"{title}\n(médiane des pairs : {median_value*100:.1f} %)")
    plt.xlabel("Poids de risque RW (%)")
    for y, rw in enumerate(d["RW"] * 100):
        plt.text(rw, y, f" {rw:.1f}", va="center", fontsize=8)
    _save(fname)


def fig_rw_change(cur, prev, title, fname):
    m = cur.merge(prev[["Name", "RW"]], on="Name", suffixes=("", "_prev"))
    m["chg"] = (m["RW"] - m["RW_prev"]) * 100
    m = m.sort_values("chg").iloc[::-1]
    colors = [GREEN if v <= 0 else RED for v in m["chg"]]
    plt.figure(figsize=(9, 6))
    plt.barh([short(n) for n in m["Name"]], m["chg"], color=colors)
    plt.axvline(0, color="black", lw=0.8)
    plt.title(title); plt.xlabel("Variation du RW (points de %)")
    for y, v in enumerate(m["chg"]):
        plt.text(v, y, f" {v:+.1f}", va="center", fontsize=8)
    _save(fname)


def fig_rw_by_group(df, quarter, approach, peers, fname):
    m = ((df["day"] == quarter) & (df["Status"] == 0) & (df["Country_rank"] == 0)
         & (df["NACE_codes"] == 0) & (df["Portfolio"] == approach)
         & (df["Exposure"].isin(EXPO_TOTAL)) & (df["Name"].isin(peers)))
    d = df[m].copy()
    d["grp"] = d["Exposure"].map(GROUP_MAP)
    agg = d.groupby(["Name", "grp"], as_index=False).agg(EAD=("EAD", "sum"), RWA=("RWA", "sum"))
    agg["RW"] = np.where(agg["EAD"] > 0, agg["RWA"] / agg["EAD"], np.nan)
    bnp = agg[agg["Name"] == "BNP Paribas"].set_index("grp")["RW"]
    med = agg.groupby("grp")["RW"].median()
    groups = [g for g in GROUP_ORDER if g in med.index]
    x = np.arange(len(groups)); w = 0.38
    plt.figure(figsize=(9, 6))
    plt.bar(x - w/2, [bnp.get(g, np.nan)*100 for g in groups], w, label="BNP Paribas", color=GREEN)
    plt.bar(x + w/2, [med.get(g, np.nan)*100 for g in groups], w, label="Médiane des pairs", color=GREY)
    plt.xticks(x, groups); plt.ylabel("Poids de risque RW (%)")
    plt.title("Poids de risque par classe d'exposition — IRB, T1 2025"); plt.legend()
    _save(fname)


def fig_timeseries(df, peers_all_quarters, fname, start="2019-09-30"):
    quarters = [q for q in sorted(df["day"].unique()) if q >= start]
    rows = []
    for q in quarters:
        g = peer_table(df, q, (IRB,), names=None)
        b = g[g["Name"] == "BNP Paribas"]
        if len(b) and b["EAD"].iloc[0] > 0:
            rows.append((q, b["EAD"].iloc[0]/1000, b["RWA"].iloc[0]/1000, b["RW"].iloc[0]*100))
    t = pd.DataFrame(rows, columns=["q", "EAD", "RWA", "RW"])
    fig, ax1 = plt.subplots(figsize=(11, 6))
    ax1.plot(t["q"], t["EAD"], color=BLUE, marker="o", ms=3, label="EAD (Md€)")
    ax1.plot(t["q"], t["RWA"], color=RED, marker="o", ms=3, label="RWA (Md€)")
    ax1.set_ylabel("Md€"); ax1.set_xticks(t["q"][::4])
    ax1.set_xticklabels(t["q"][::4], rotation=45, ha="right", fontsize=8)
    ax2 = ax1.twinx(); ax2.plot(t["q"], t["RW"], color=GREEN, marker="s", ms=3, label="RW (%)")
    ax2.set_ylabel("RW (%)")
    ax1.set_title("BNP Paribas — EAD, RWA et poids de risque en IRB (2019–2025)")
    l1, la1 = ax1.get_legend_handles_labels(); l2, la2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, la1 + la2, loc="upper left", fontsize=8)
    _save(fname)


def fig_geography(df, quarter, fname, top=10):
    labels = country_labels()
    m = ((df["day"] == quarter) & (df["LEI_Code"] == BNP_LEI) & (df["Status"] == 0)
         & (df["Country_rank"] > 0) & (df["NACE_codes"] == 0)
         & (df["Portfolio"].isin((SA, IRB))) & (df["Exposure"].isin(EXPO_TOTAL)))
    g = df[m].groupby("Country", as_index=False)["EAD"].sum()
    g["pays"] = g["Country"].map(labels).fillna(g["Country"].astype(str))
    g = g.sort_values("EAD", ascending=False).head(top).iloc[::-1]
    plt.figure(figsize=(9, 6))
    plt.barh(g["pays"], g["EAD"]/1000, color=BLUE)
    plt.title("BNP Paribas — principales expositions par pays de contrepartie (T1 2025)")
    plt.xlabel("EAD (Md€)")
    for y, v in enumerate(g["EAD"]/1000):
        plt.text(v, y, f" {v:,.0f}", va="center", fontsize=8)
    _save(fname)


def main():
    df = load_base()

    # Groupe de pairs = Top 15 (et Top 10) par EAD total (IRB+SA), au T1 2025.
    total_all = peer_table(df, QUARTER, (SA, IRB))
    PEERS15 = list(total_all.head(TOP_PEERS)["Name"])
    PEERS10 = list(total_all.head(TOP_MEDIAN)["Name"])

    # Tables restreintes au groupe de pairs.
    total = peer_table(df, QUARTER, (SA, IRB), names=PEERS15)
    irb = peer_table(df, QUARTER, (IRB,), names=PEERS15)
    sa = peer_table(df, QUARTER, (SA,), names=PEERS15)
    irb_prev = peer_table(df, PREV_QUARTER, (IRB,), names=PEERS15)
    sa_prev = peer_table(df, PREV_QUARTER, (SA,), names=PEERS15)

    # Médianes de référence : Top 10 (comme dans le rapport).
    irb10 = peer_table(df, QUARTER, (IRB,), names=PEERS10)
    sa10 = peer_table(df, QUARTER, (SA,), names=PEERS10)
    med_irb = irb10["RW"].median()
    med_sa = sa10["RW"].median()

    b = total[total["Name"] == "BNP Paribas"]
    print(f"Contrôle BNP (IRB+SA) : EAD={b['EAD'].iloc[0]:,.0f}  RWA={b['RWA'].iloc[0]:,.0f}  "
          f"RW={b['RW'].iloc[0]*100:.1f}%")
    print(f"Médiane RW IRB (Top 10) = {med_irb*100:.1f}%  (cible 25,3)")

    total.assign(EAD_Md=(total.EAD/1000).round(0), RWA_Md=(total.RWA/1000).round(0),
                 RW=(total.RW*100).round(1))[["Name", "EAD_Md", "RWA_Md", "RW"]] \
        .to_csv(FIG_DIR / "peer_table_Q1_2025.csv", index=False)

    fig_ranking(total, "EAD", "Top 15 banques par exposition — IRB+SA (T1 2025)", "01_top15_EAD_total.png")
    fig_ranking(irb, "EAD", "Top 15 banques par exposition — IRB (T1 2025)", "02_top15_EAD_IRB.png")
    fig_ranking(irb, "RWA", "Top 15 banques par RWA — IRB (T1 2025)", "04_top15_RWA_IRB.png")
    fig_ranking(sa, "RWA", "Top 15 banques par RWA — standard (T1 2025)", "05_top15_RWA_SA.png")
    fig_rw_vs_median(irb, med_irb, "Poids de risque vs pairs — IRB (T1 2025)", "08_RW_vs_median_IRB.png")
    fig_rw_vs_median(sa, med_sa, "Poids de risque vs pairs — standard (T1 2025)", "09_RW_vs_median_SA.png")
    fig_rw_change(irb, irb_prev, "Variation du poids de risque T4 2024 → T1 2025 — IRB", "10_RW_change_IRB.png")
    fig_rw_change(sa, sa_prev, "Variation du poids de risque T4 2024 → T1 2025 — standard", "11_RW_change_SA.png")
    fig_rw_by_group(df, QUARTER, IRB, PEERS15, "12_RW_by_group_IRB.png")
    fig_timeseries(df, None, "14_BNP_timeseries.png")
    fig_geography(df, QUARTER, "15_BNP_geography.png")

    print("Figures enregistrées dans :", FIG_DIR)


if __name__ == "__main__":
    main()
