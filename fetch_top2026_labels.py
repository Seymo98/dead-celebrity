"""
Fetch English labels and short descriptions from Wikidata wbgetentities API
for the top 50 highest-sitelink 2026 YTD deaths in outputs/top50_deaths_2026_ytd.csv.
"""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import requests

IN_PATH = Path("outputs/top50_deaths_2026_ytd.csv")
OUT_PATH = Path("outputs/top50_deaths_2026_ytd_labeled.csv")
API_URL = "https://www.wikidata.org/w/api.php"
HEADERS = {
    "User-Agent": "CelebrityMortalityResearch/1.2 (Python/requests; academic demographic analysis)"
}


def main() -> None:
    df = pd.read_csv(IN_PATH)
    df = df.sort_values(by=["sitelinks", "id"], ascending=[False, True]).reset_index(drop=True)
    qids = df["id"].tolist()
    params = {
        "action": "wbgetentities",
        "ids": "|".join(qids[:50]),
        "props": "labels|descriptions",
        "languages": "en|mul",
        "format": "json",
    }
    resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    entities = resp.json().get("entities", {})

    labels = []
    descs = []
    for qid in df["id"]:
        ent = entities.get(qid, {})
        lbl_map = ent.get("labels", {})
        lbl = (
            lbl_map.get("en", {}).get("value")
            or lbl_map.get("mul", {}).get("value")
            or ""
        )
        dsc_map = ent.get("descriptions", {})
        dsc = (
            dsc_map.get("en", {}).get("value")
            or dsc_map.get("mul", {}).get("value")
            or ""
        )
        labels.append(lbl)
        descs.append(dsc)

    df["name"] = labels
    df["description"] = descs
    df.to_csv(OUT_PATH, index=False)
    print(f"Saved labeled top-50 2026 deaths to {OUT_PATH}")
    age_col = "attained_age" if "attained_age" in df.columns else "approx_age"
    cols = [c for c in ["id", "name", "birth_year", "dod", age_col, "sitelinks", "description"] if c in df.columns]
    print(df[cols].head(25).to_string(index=False))


if __name__ == "__main__":
    main()
