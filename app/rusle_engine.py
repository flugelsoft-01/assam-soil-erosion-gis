"""Modified RUSLE + Gradient Boosting Erosion Risk Engine for Assam."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, cohen_kappa_score, f1_score, recall_score
from sklearn.model_selection import StratifiedKFold

RISK_TIERS = ["Negligible", "Low", "Moderate", "High", "Very High"]
EPOCHS = ["2025-Q4", "2026-Q1", "2026-Q2", "2026-Q3"]
EPOCH_LABELS = {
    "2025-Q4": "2025 Q4 (Post-Monsoon)",
    "2026-Q1": "2026 Q1 (Dry / Winter)",
    "2026-Q2": "2026 Q2 (Pre-Monsoon)",
    "2026-Q3": "2026 Q3 (Monsoon Peak)",
}

# Seasonal multipliers for Rainfall Erosivity (R) and NDVI vegetation cover
EPOCH_CLIMATE = {
    "2025-Q4": {"r_mult": 0.65, "ndvi_shift": 0.04},
    "2026-Q1": {"r_mult": 0.35, "ndvi_shift": -0.05},
    "2026-Q2": {"r_mult": 0.85, "ndvi_shift": -0.02},
    "2026-Q3": {"r_mult": 1.45, "ndvi_shift": 0.06},
}


@dataclass
class WatershedSeed:
    id: str
    name: str
    district: str
    block: str
    is_pilot: bool
    lat: float
    lon: float
    area_ha: float
    population: int
    soil_type: str
    base_r: float
    k_factor: float
    ls_factor: float
    slope_deg: float
    base_ndvi: float
    ndvi_trend: float  # negative = degrading vegetation, positive = recovering
    p_factor: float
    land_use: str


WATERSHED_SEEDS: list[WatershedSeed] = [
    # Pilot District 1: Kamrup Rural
    WatershedSeed("WS-KMR-01", "Kulsi Foothill Micro-Watershed", "Kamrup Rural", "Chhaygaon", True, 25.95, 91.38, 1840, 6200, "Red Loamy", 1680, 0.31, 6.8, 16.4, 0.44, -0.045, 0.85, "Degraded Forest / Shrub"),
    WatershedSeed("WS-KMR-02", "Boko-Singra Upland", "Kamrup Rural", "Boko", True, 25.92, 91.22, 2150, 7400, "Lateritic Loam", 1740, 0.33, 7.4, 18.1, 0.41, -0.052, 0.90, "Shifting Cultivation"),
    WatershedSeed("WS-KMR-03", "Palashbari Bank Zone", "Kamrup Rural", "Rampur", True, 26.12, 91.51, 1420, 9100, "Alluvial Silt", 1590, 0.38, 1.4, 3.2, 0.52, -0.028, 0.70, "Cropland / Riverine"),
    WatershedSeed("WS-KMR-04", "Rani Reserve Fringe", "Kamrup Rural", "Rani", True, 26.02, 91.61, 1650, 4800, "Red Sandy Loam", 1640, 0.28, 5.2, 13.0, 0.61, 0.015, 0.65, "Mixed Forest"),

    # Pilot District 2: Goalpara
    WatershedSeed("WS-GLP-01", "Dudhnoi-Krishnai Sub-Basin", "Goalpara", "Dudhnoi", True, 25.98, 90.73, 2410, 8300, "Lateritic Clay Loam", 1820, 0.34, 5.9, 14.2, 0.43, -0.041, 0.88, "Cropland / Foothill"),
    WatershedSeed("WS-GLP-02", "Lakhipur Foothill Terrace", "Goalpara", "Lakhipur", True, 26.03, 90.31, 1980, 6700, "Alluvial Loam", 1760, 0.36, 3.8, 9.5, 0.48, -0.018, 0.75, "Rainfed Agriculture"),
    WatershedSeed("WS-GLP-03", "Matia Char-Catchment", "Goalpara", "Matia", True, 26.08, 90.62, 1560, 7900, "Silty Alluvium", 1710, 0.39, 1.2, 2.8, 0.46, -0.022, 0.80, "Riverine Cropland"),
    WatershedSeed("WS-GLP-04", "Balijana Slope Sector", "Goalpara", "Balijana", True, 26.14, 90.52, 1730, 5400, "Red Loamy", 1690, 0.29, 4.1, 10.6, 0.58, 0.012, 0.60, "Agroforestry"),

    # Pilot District 3: Karbi Anglong
    WatershedSeed("WS-KBA-01", "Diphu-Lumding Hill Slope", "Karbi Anglong", "Diphu", True, 25.84, 93.43, 2890, 5100, "Mountain Skeletal Loam", 1950, 0.35, 11.8, 25.4, 0.38, -0.062, 0.95, "Jhum / Open Scrub"),
    WatershedSeed("WS-KBA-02", "Bokajan Ridge Catchment", "Karbi Anglong", "Bokajan", True, 26.01, 93.77, 2340, 6100, "Red Lateritic", 1880, 0.32, 9.6, 21.8, 0.45, -0.038, 0.85, "Degraded Woodland"),
    WatershedSeed("WS-KBA-03", "Howraghat Valley Fringe", "Karbi Anglong", "Howraghat", True, 26.11, 93.04, 2120, 6900, "Clay Loam", 1790, 0.30, 4.9, 11.5, 0.54, 0.018, 0.65, "Terraced Cropland"),
    WatershedSeed("WS-KBA-04", "Dokmoka Foothill Sector", "Karbi Anglong", "Samelangso", True, 26.21, 93.19, 2560, 4200, "Sandy Clay Loam", 1840, 0.31, 8.7, 19.6, 0.49, -0.031, 0.82, "Jhum Cultivation"),

    # Additional Assam Districts for State-wide Coverage
    WatershedSeed("WS-DHB-01", "Gauripur Floodplain", "Dhubri", "Gauripur", False, 26.08, 89.96, 1790, 10200, "Sandy Silt Alluvium", 1890, 0.41, 0.9, 1.9, 0.45, -0.025, 0.80, "Intensive Cropland"),
    WatershedSeed("WS-DHB-02", "Bilasipara Bank Zone", "Dhubri", "Bilasipara", False, 26.23, 90.23, 1920, 8800, "Silty Loam", 1850, 0.39, 1.1, 2.3, 0.50, -0.014, 0.72, "Riverine Agriculture"),
    WatershedSeed("WS-DMH-01", "Haflong Steep Escarpment", "Dima Hasao", "Haflong", False, 25.17, 93.01, 3120, 3900, "Hill Loam", 2240, 0.34, 13.4, 28.2, 0.40, -0.055, 0.92, "Shifting Cultivation"),
    WatershedSeed("WS-DMH-02", "Maibang Gorge Catchment", "Dima Hasao", "Maibang", False, 25.30, 93.13, 2740, 3400, "Mountain Loam", 2150, 0.32, 11.2, 24.5, 0.53, -0.019, 0.78, "Mixed Hill Forest"),
    WatershedSeed("WS-JRT-01", "Majuli-Jorhat River Margin", "Jorhat", "Jorhat East", False, 26.76, 94.22, 1680, 9600, "Alluvial Silt", 1740, 0.38, 0.8, 1.6, 0.57, 0.008, 0.62, "Paddy & Tea"),
    WatershedSeed("WS-JRT-02", "Titabor Tea Belt", "Jorhat", "Titabor", False, 26.59, 94.19, 1890, 7200, "Acidic Clay Loam", 1780, 0.26, 2.1, 4.8, 0.68, 0.014, 0.48, "Tea Plantation"),
    WatershedSeed("WS-CCH-01", "Silchar-Barak Upland", "Cachar", "Sonai", False, 24.73, 92.89, 2210, 8400, "Reddish Clay Loam", 2180, 0.33, 5.4, 12.8, 0.47, -0.034, 0.84, "Degraded Hillock"),
    WatershedSeed("WS-CCH-02", "Lakhipur Barak Catchment", "Cachar", "Lakhipur", False, 24.79, 93.02, 2050, 6300, "Lateritic Loam", 2210, 0.31, 6.7, 15.1, 0.55, 0.005, 0.70, "Orchard & Forest"),
    WatershedSeed("WS-LKP-01", "Subansiri Foothill Fan", "Lakhimpur", "North Lakhimpur", False, 27.24, 94.11, 2450, 7800, "Coarse Alluvial", 2120, 0.37, 3.6, 8.2, 0.49, -0.029, 0.79, "Piedmont Cropland"),
    WatershedSeed("WS-LKP-02", "Dhakuakhana Plain", "Lakhimpur", "Dhakuakhana", False, 27.21, 94.44, 1760, 6900, "Silty Alluvium", 2060, 0.35, 1.0, 2.1, 0.60, 0.011, 0.58, "Wetland / Paddy"),
    WatershedSeed("WS-NGN-01", "Kampur Kopili Basin", "Nagaon", "Kampur", False, 26.16, 92.65, 2010, 8100, "Alluvial Clay", 1580, 0.32, 1.9, 4.3, 0.53, -0.015, 0.71, "Cropland"),
    WatershedSeed("WS-SPT-01", "Balipara Foothill Corridor", "Sonitpur", "Balipara", False, 26.83, 92.78, 2280, 5900, "Piedmont Sandy Loam", 1920, 0.30, 5.8, 13.7, 0.51, -0.027, 0.76, "Forest Fringe"),
]


def compute_c_factor(ndvi: float) -> float:
    """Van der Knijff et al. (2000) NDVI-to-C-factor formulation."""
    ndvi_clamped = max(0.05, min(0.88, ndvi))
    c_val = math.exp(-2.0 * (ndvi_clamped / (1.0 - ndvi_clamped)))
    return round(max(0.005, min(0.85, c_val)), 4)


def classify_soil_loss(soil_loss_t_ha_yr: float) -> tuple[str, float]:
    """Map annual soil loss (t/ha/yr) to 5-tier risk class and normalized 0-100 score."""
    score = round(min(99.0, max(4.0, (soil_loss_t_ha_yr / 55.0) * 100.0)), 1)
    if soil_loss_t_ha_yr < 5.0:
        return "Negligible", score
    if soil_loss_t_ha_yr < 12.0:
        return "Low", score
    if soil_loss_t_ha_yr < 25.0:
        return "Moderate", score
    if soil_loss_t_ha_yr < 42.0:
        return "High", score
    return "Very High", score


def make_polygon(lat: float, lon: float, seed_idx: int) -> list[list[float]]:
    """Generate a realistic irregular micro-watershed polygon around centroid [lat, lon]."""
    angles = [0, 52, 110, 168, 225, 285, 330]
    coords: list[list[float]] = []
    for i, ang in enumerate(angles):
        rad = math.radians(ang)
        r_lat = 0.036 + 0.014 * math.sin(seed_idx * 1.7 + i * 1.1)
        r_lon = 0.044 + 0.016 * math.cos(seed_idx * 1.3 + i * 0.9)
        coords.append([round(lat + r_lat * math.sin(rad), 5), round(lon + r_lon * math.cos(rad), 5)])
    coords.append(coords[0])
    return coords


class GeoErosionModel:
    """Hybrid Modified RUSLE + Gradient Boosting Ensemble Engine."""

    def __init__(self) -> None:
        self.extra_ground_truth: list[dict[str, Any]] = []
        self.clf: GradientBoostingClassifier | None = None
        self.validation_metrics: dict[str, Any] = {}
        self._train_model()

    def _generate_reference_dataset(self) -> tuple[np.ndarray, np.ndarray]:
        rng = np.random.default_rng(42)
        n = 600
        # Balanced sampling across Assam's topographic & rainfall regimes so all 5 risk tiers are well-represented
        r_vals = rng.uniform(550, 3100, n)
        k_vals = rng.uniform(0.20, 0.42, n)
        ls_vals = np.concatenate([
            rng.uniform(0.5, 3.0, n // 3),
            rng.uniform(3.0, 8.5, n // 3),
            rng.uniform(8.5, 16.0, n - 2 * (n // 3)),
        ])
        rng.shuffle(ls_vals)
        ndvi_vals = rng.uniform(0.20, 0.78, n)
        c_vals = np.array([compute_c_factor(float(v)) for v in ndvi_vals])
        p_vals = rng.uniform(0.45, 1.0, n)
        slope_vals = np.clip(ls_vals * 2.1 + rng.normal(0, 0.9, n), 1.0, 32.0)

        soil_loss = r_vals * k_vals * ls_vals * c_vals * p_vals * 0.018
        soil_loss_noisy = soil_loss * rng.normal(1.0, 0.04, n)

        labels = np.array([RISK_TIERS.index(classify_soil_loss(float(s))[0]) for s in soil_loss_noisy])
        features = np.column_stack([
            r_vals, k_vals, ls_vals, c_vals, p_vals, ndvi_vals, slope_vals, soil_loss,
        ])

        # Append any field-verified observations as higher-weight calibration samples
        if self.extra_ground_truth:
            extra_x = []
            extra_y = []
            for obs in self.extra_ground_truth:
                obs_rusle = obs["r_factor"] * obs["k_factor"] * obs["ls_factor"] * obs["c_factor"] * obs["p_factor"] * 0.018
                extra_x.append([
                    obs["r_factor"],
                    obs["k_factor"],
                    obs["ls_factor"],
                    obs["c_factor"],
                    obs["p_factor"],
                    obs["ndvi"],
                    obs["slope_deg"],
                    obs_rusle,
                ])
                extra_y.append(RISK_TIERS.index(obs["observed_tier"]))
            features = np.vstack([features, np.array(extra_x)])
            labels = np.concatenate([labels, np.array(extra_y)])

        return features, labels

    def _train_model(self) -> None:
        X, y = self._generate_reference_dataset()
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        oof_preds = np.zeros_like(y)

        for train_idx, val_idx in skf.split(X, y):
            fold_clf = GradientBoostingClassifier(
                n_estimators=90, max_depth=3, learning_rate=0.08, random_state=42
            )
            fold_clf.fit(X[train_idx], y[train_idx])
            oof_preds[val_idx] = fold_clf.predict(X[val_idx])

        acc = float(accuracy_score(y, oof_preds))
        kappa = float(cohen_kappa_score(y, oof_preds))
        f1_macro = float(f1_score(y, oof_preds, average="macro", zero_division=0))
        high_risk_true = (y >= 3).astype(int)
        high_risk_pred = (oof_preds >= 3).astype(int)
        high_recall = float(recall_score(high_risk_true, high_risk_pred, zero_division=0))

        final_clf = GradientBoostingClassifier(
            n_estimators=100, max_depth=3, learning_rate=0.08, random_state=42
        )
        final_clf.fit(X, y)
        self.clf = final_clf

        self.validation_metrics = {
            "overall_accuracy": round(acc * 100, 1),
            "kappa_coefficient": round(kappa, 3),
            "macro_f1": round(f1_macro, 3),
            "high_risk_recall": round(high_recall * 100, 1),
            "training_samples": int(len(y)),
            "field_calibration_samples": len(self.extra_ground_truth),
            "model_version": f"RUSLE-GBDT-v1.{len(self.extra_ground_truth)}",
        }

    def add_field_calibration(self, record: dict[str, Any]) -> dict[str, Any]:
        self.extra_ground_truth.append(record)
        self._train_model()
        return self.validation_metrics

    def evaluate_watershed_epoch(self, seed: WatershedSeed, epoch: str, idx: int) -> dict[str, Any]:
        epoch_idx = EPOCHS.index(epoch)
        clim = EPOCH_CLIMATE[epoch]
        r_val = round(seed.base_r * clim["r_mult"], 1)
        ndvi = round(max(0.15, min(0.85, seed.base_ndvi + clim["ndvi_shift"] + seed.ndvi_trend * epoch_idx * 0.5)), 3)
        c_val = compute_c_factor(ndvi)

        # Modified RUSLE scaled to t/ha/yr
        soil_loss = round(r_val * seed.k_factor * seed.ls_factor * c_val * seed.p_factor * 0.018, 2)
        rusle_tier, base_score = classify_soil_loss(soil_loss)

        assert self.clf is not None
        feat = np.array([[
            r_val, seed.k_factor, seed.ls_factor, c_val, seed.p_factor, ndvi, seed.slope_deg, soil_loss,
        ]])
        probs = self.clf.predict_proba(feat)[0]
        ml_idx = int(np.argmax(probs))
        ml_tier = RISK_TIERS[ml_idx]
        ml_confidence = round(float(probs[ml_idx]) * 100, 1)

        # Blend RUSLE physics tier with ML calibration
        blended_score = round(0.6 * base_score + 0.4 * ((ml_idx + 0.5) / 5.0 * 100.0), 1)

        if seed.ndvi_trend <= -0.03:
            bfast_status = "Worsening"
        elif seed.ndvi_trend >= 0.01:
            bfast_status = "Improving"
        else:
            bfast_status = "Stable"

        return {
            "id": seed.id,
            "name": seed.name,
            "district": seed.district,
            "block": seed.block,
            "is_pilot": seed.is_pilot,
            "lat": seed.lat,
            "lon": seed.lon,
            "polygon": make_polygon(seed.lat, seed.lon, idx),
            "area_ha": seed.area_ha,
            "population": seed.population,
            "soil_type": seed.soil_type,
            "land_use": seed.land_use,
            "epoch": epoch,
            "epoch_label": EPOCH_LABELS[epoch],
            "factors": {
                "R": r_val,
                "K": seed.k_factor,
                "LS": seed.ls_factor,
                "C": c_val,
                "P": seed.p_factor,
            },
            "ndvi": ndvi,
            "slope_deg": seed.slope_deg,
            "soil_loss_t_ha_yr": soil_loss,
            "rusle_tier": rusle_tier,
            "risk_tier": ml_tier,
            "risk_score": blended_score,
            "ml_confidence_pct": ml_confidence,
            "bfast_trend": bfast_status,
        }

    def get_all_watersheds(self, epoch: str = "2026-Q3") -> list[dict[str, Any]]:
        if epoch not in EPOCHS:
            epoch = "2026-Q3"
        items = [self.evaluate_watershed_epoch(s, epoch, i) for i, s in enumerate(WATERSHED_SEEDS)]
        items.sort(key=lambda x: x["risk_score"], reverse=True)
        for rank, item in enumerate(items, start=1):
            item["priority_rank"] = rank
        return items

    def get_watershed_timeseries(self, watershed_id: str) -> dict[str, Any] | None:
        for i, seed in enumerate(WATERSHED_SEEDS):
            if seed.id == watershed_id:
                history = [self.evaluate_watershed_epoch(seed, ep, i) for ep in EPOCHS]
                latest = history[-1]
                return {
                    **latest,
                    "timeseries": [
                        {
                            "epoch": h["epoch"],
                            "epoch_label": h["epoch_label"],
                            "ndvi": h["ndvi"],
                            "soil_loss_t_ha_yr": h["soil_loss_t_ha_yr"],
                            "risk_score": h["risk_score"],
                            "risk_tier": h["risk_tier"],
                            "R": h["factors"]["R"],
                            "C": h["factors"]["C"],
                        }
                        for h in history
                    ],
                }
        return None
