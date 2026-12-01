"""
Why did the model rate a roof "not suitable"? Write up to two reasons per roof, from SHAP.

The LLM explanation layer must not invent reasons. For every roof that Extra Trees (the main
model) rates not suitable, this script lists the two features that pushed the decision most
strongly towards "not suitable", translated into plain reason keys, together with the value
the explanation text may quote. The LLM only rewords these reasons.

The model is refitted exactly as in predict_all_roofs.py (same training labels, features,
median filling and seed 42), so the reasons belong to the same model that made the decision.
The script checks this: if any refitted decision differs from cati_uygunluk.csv it stops.

Usage (run from proje/uygunluk_modeli, needs shap)
    python suitability_reasons.py ../../model_verisi/uygunluk

Output: uygunluk_nedenleri.csv, one row per roof rated not suitable by the model
(full-PV roofs and the two non-roof records are left out: they get no model reason)
    cati_id
    neden_1, deger_1    first reason key and the value to quote (empty if the reason has no value)
    neden_2, deger_2    second reason, empty if only one reason was found

Reason keys and the unit of their value
    small_usable_area          net usable area, m2
    small_roof                 gross roof area, m2
    narrow_roof                roof width, m
    setbacks_take_large_share  net area as a share of gross area, %
    split_into_parts           number of separate parts
    partly_covered_by_pv       share already covered by existing panels, %
    long_narrow_shape, irregular_shape, openings_in_roof   no value
Orientation, specific yield and is_pitched are never used as reasons: in this data they only
mark the region (one value per region; every pitched roof is a Çiğli school), so they would not
be a real reason for a single roof.
"""
import os
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.base import clone

import suitability_model as sm

warnings.filterwarnings("ignore")

MAX_REASONS = 2


def reason_for(feature, row):
    """Map a model feature to (reason key, value to quote). None if the feature is not a reason."""
    if feature == "net_area_m2":
        return "small_usable_area", int(round(row["net_area_m2"]))
    if feature == "gross_area_m2":
        return "small_roof", int(round(row["gross_area_m2"]))
    if feature in ("width_m", "inscribed_circle_radius_m"):
        return "narrow_roof", round(float(row["width_m"]), 1)
    if feature == "net_to_gross_ratio":
        return "setbacks_take_large_share", int(round(100 * row["net_to_gross_ratio"]))
    if feature == "aspect_ratio":
        return "long_narrow_shape", None
    if feature in ("rectangularity", "solidity", "compactness"):
        return "irregular_shape", None
    if feature == "n_parts":
        return "split_into_parts", int(row["n_parts"])
    if feature == "n_holes":
        return "openings_in_roof", None
    if feature == "existing_pv_share":
        return "partly_covered_by_pv", int(round(100 * row["existing_pv_share"]))
    return None  # orientation, specific yield and is_pitched: region proxies, not reasons


def main():
    import shap

    out_dir = sys.argv[1] if len(sys.argv) > 1 else "results"
    roofs = sm.load_roofs()
    train = sm.load_training_set(roofs)

    # Same preparation and model as predict_all_roofs.py
    median = train[sm.FEATURES].median()
    X_train = train[sm.FEATURES].fillna(median).to_numpy()
    y_train = train["y"].to_numpy()
    model = clone(sm.build_models(y_train)["extra_trees"]).set_params(random_state=sm.SEED)
    model.fit(X_train, y_train)

    X_all = roofs[sm.FEATURES].fillna(median).to_numpy()
    fully_covered = (roofs["pv_status"] == sm.PV_FULL).to_numpy()
    decision, _ = sm.predict_with_rule_override(model, X_all, fully_covered)

    # Safety check: the refitted model must reproduce the published decisions exactly.
    published = pd.read_csv(os.path.join(out_dir, "cati_uygunluk.csv")).set_index("cati_id")["uygun_et"]
    differs = (published.loc[roofs["roof_id"]].to_numpy() != decision).sum()
    if differs:
        sys.exit(f"Refitted Extra Trees differs from cati_uygunluk.csv on {differs} roofs; stop.")

    not_a_roof = set(pd.read_csv(os.path.join(out_dir, "cati_uygunluk.csv"))
                     .query("cati_degil == True")["cati_id"])
    need = (decision == 0) & ~fully_covered & ~roofs["roof_id"].isin(not_a_roof).to_numpy()
    subset = roofs[need].reset_index(drop=True)
    X = subset[sm.FEATURES].fillna(median).to_numpy()

    values = shap.TreeExplainer(model).shap_values(X)
    if isinstance(values, list):
        values = values[1]
    values = np.asarray(values)
    if values.ndim == 3:                       # (roofs, features, classes): keep class "suitable"
        values = values[:, :, 1]

    rows = []
    for i, roof_id in enumerate(subset["roof_id"]):
        picked, used = [], set()
        for j in np.argsort(values[i]):        # most negative first = strongest push to "not suitable"
            if values[i, j] >= 0 or len(picked) == MAX_REASONS:
                break
            reason = reason_for(sm.FEATURES[j], subset.loc[i])
            if reason is None or reason[0] in used:
                continue
            used.add(reason[0])
            picked.append(reason)
        row = {"cati_id": int(roof_id)}
        for k in range(MAX_REASONS):
            key, value = picked[k] if k < len(picked) else (None, None)
            row[f"neden_{k + 1}"], row[f"deger_{k + 1}"] = key, value
        rows.append(row)

    out = pd.DataFrame(rows)
    path = os.path.join(out_dir, "uygunluk_nedenleri.csv")
    out.to_csv(path, index=False)
    counts = pd.concat([out["neden_1"], out["neden_2"]]).value_counts().to_dict()
    print(f"Saved {path}: {len(out)} roofs rated not suitable")
    print("  roofs without any reason:", int(out["neden_1"].isna().sum()))
    print("  reason counts:", counts)


if __name__ == "__main__":
    main()
