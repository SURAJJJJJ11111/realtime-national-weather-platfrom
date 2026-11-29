"""
Compute inter-annotator agreement (Cohen's kappa) for Phase 4 citizen reports
and export consensus-labelled reports for classifier evaluation.

Input CSV columns: id,message,annotator_1,annotator_2
Outputs:
  - results/annotator_agreement.json
  - experiments/data/real_citizen_reports.csv (rows where annotators agree)
"""
import argparse
import json
import os
from datetime import datetime, timezone
import pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "results", "annotator_agreement.json")
CONSENSUS_OUT = os.path.join(ROOT, "experiments", "data", "real_citizen_reports.csv")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="CSV with id,message,annotator_1,annotator_2")
    args = parser.parse_args()

    df = pd.read_csv(args.input).dropna(subset=["message", "annotator_1", "annotator_2"])
    kappa = float(cohen_kappa_score(df["annotator_1"], df["annotator_2"]))
    agree_mask = df["annotator_1"] == df["annotator_2"]

    consensus = df[agree_mask][["message", "annotator_1"]].rename(columns={"annotator_1": "label"})
    os.makedirs(os.path.dirname(CONSENSUS_OUT), exist_ok=True)
    consensus.to_csv(CONSENSUS_OUT, index=False)

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_reports": int(len(df)),
        "agreed_reports": int(agree_mask.sum()),
        "agreement_pct": round(float(agree_mask.mean() * 100.0), 2),
        "cohens_kappa": round(kappa, 4),
        "consensus_csv": CONSENSUS_OUT,
    }
    with open(DEFAULT_OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Cohen's kappa = {kappa:.4f} ({agree_mask.sum()}/{len(df)} agreed). Wrote {DEFAULT_OUT}")


if __name__ == "__main__":
    main()
