"""Generate high-resolution technical diagrams and validation charts for Proposal & PoW PDFs."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import confusion_matrix
from sklearn.model_selection import StratifiedKFold
from sklearn.ensemble import GradientBoostingClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.rusle_engine import RISK_TIERS, GeoErosionModel

OUT_DIR = ROOT / "outputs"
OUT_DIR.mkdir(exist_ok=True)


def make_workflow_comparison() -> Path:
    out = OUT_DIR / "workflow_comparison.png"
    fig, ax = plt.subplots(figsize=(9.0, 3.6), dpi=180)
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 4.2)

    ax.text(5.0, 3.9, "Operational Transformation: Current Manual Workflow vs. GeoErosion AI", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#0d2b24")

    # Top row: Current
    ax.text(0.2, 2.85, "CURRENT\n(Reactive)", ha="left", va="center", fontsize=8.5, fontweight="bold", color="#b91c1c")
    curr_steps = ["Ad-hoc Field\nSurveys", "Paper / Verbal\nReporting", "Static Historical\nMaps", "Untargeted\nAllocation"]
    for i, label in enumerate(curr_steps):
        x = 1.6 + i * 2.1
        box = mpatches.FancyBboxPatch((x, 2.45), 1.7, 0.8, boxstyle="round,pad=0.08", facecolor="#fef2f2", edgecolor="#ef4444", linewidth=1.2)
        ax.add_patch(box)
        ax.text(x + 0.85, 2.85, label, ha="center", va="center", fontsize=8, color="#7f1d1d")
        if i < 3:
            ax.annotate("", xy=(x + 2.05, 2.85), xytext=(x + 1.75, 2.85), arrowprops=dict(arrowstyle="->", color="#ef4444", lw=1.5))

    # Bottom row: Proposed
    ax.text(0.2, 1.15, "PROPOSED\n(Proactive)", ha="left", va="center", fontsize=8.5, fontweight="bold", color="#0f5c4d")
    prop_steps = ["Bi-Monthly\nSatellite + DEM", "Hybrid RUSLE\n+ GBDT Model", "5-Tier Priority\nGIS Dashboard", "Offline Field\nSync & Recalibrate"]
    for i, label in enumerate(prop_steps):
        x = 1.6 + i * 2.1
        box = mpatches.FancyBboxPatch((x, 0.75), 1.7, 0.8, boxstyle="round,pad=0.08", facecolor="#ecfdf5", edgecolor="#0f5c4d", linewidth=1.4)
        ax.add_patch(box)
        ax.text(x + 0.85, 1.15, label, ha="center", va="center", fontsize=8, fontweight="bold", color="#0d2b24")
        if i < 3:
            ax.annotate("", xy=(x + 2.05, 1.15), xytext=(x + 1.75, 1.15), arrowprops=dict(arrowstyle="->", color="#0f5c4d", lw=1.6))

    # Feedback arrow
    ax.annotate("Closed-Loop Ground-Truth Calibration", xy=(3.7, 0.65), xytext=(7.2, 0.25),
                ha="center", fontsize=7.5, color="#0f5c4d", fontweight="bold",
                arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=-0.18", color="#0f5c4d", lw=1.2, linestyle="--"))

    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def make_architecture_diagram() -> Path:
    out = OUT_DIR / "architecture_diagram.png"
    fig, ax = plt.subplots(figsize=(9.0, 4.2), dpi=180)
    ax.axis("off")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.0)

    ax.text(5.0, 4.7, "GeoErosion AI — End-to-End Solution Architecture", ha="center", va="center", fontsize=11.5, fontweight="bold", color="#0d2b24")

    layers = [
        (3.6, "#eff6ff", "#2563eb", "1. Data Ingestion Layer", ["Sentinel-2 (10m) & SAR", "SRTM DEM (30m)", "IMD / CHIRPS Rainfall", "NBSS&LUP Soil K-Factor"]),
        (2.4, "#ecfdf5", "#0f5c4d", "2. RUSLE + AI/ML Engine", ["Modified RUSLE (R·K·LS·C·P)", "GBDT Risk Classifier", "BFAST NDVI Change", "5-Fold Spatial CV"]),
        (1.2, "#fff7ed", "#d95d16", "3. Edge API & Spatial Layer", ["Cloudflare Workers / FastAPI", "OGC GeoJSON & CSV Export", "5-Tier Priority Ranking", "Audit & DPDPA Controls"]),
        (0.1, "#f8fafc", "#334155", "4. User Interfaces", ["GIS Web Dashboard (Leaflet)", "Temporal & Model Analytics", "Offline Field Companion", "localStorage / D1 Sync"]),
    ]

    for y, bg, edge, title, items in layers:
        outer = mpatches.FancyBboxPatch((0.3, y), 9.4, 0.9, boxstyle="round,pad=0.06", facecolor=bg, edgecolor=edge, linewidth=1.3)
        ax.add_patch(outer)
        ax.text(0.5, y + 0.68, title, ha="left", va="center", fontsize=8.5, fontweight="bold", color=edge)
        for j, item in enumerate(items):
            bx = 0.5 + j * 2.3
            inner = mpatches.FancyBboxPatch((bx, y + 0.12), 2.1, 0.38, boxstyle="round,pad=0.04", facecolor="#ffffff", edgecolor=edge, linewidth=0.8)
            ax.add_patch(inner)
            ax.text(bx + 1.05, y + 0.31, item, ha="center", va="center", fontsize=7.3, color="#1e293b")

    for y_top in [3.55, 2.35, 1.15]:
        ax.annotate("", xy=(5.0, y_top - 0.18), xytext=(5.0, y_top), arrowprops=dict(arrowstyle="->", color="#475569", lw=1.6))

    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def make_gantt_timeline() -> Path:
    out = OUT_DIR / "gantt_timeline.png"
    phases = [
        ("Phase 5: Pilot Deploy & KT", 28, 8, "#0e7490"),
        ("Phase 4: Internal Test & UAT", 20, 8, "#d95d16"),
        ("Phase 3C/D: Web & Mobile Apps", 14, 7, "#0f5c4d"),
        ("Phase 3A/B: Data & RUSLE-ML", 8, 8, "#1a8c73"),
        ("Phase 2: Architecture & UX", 4, 4, "#2563eb"),
        ("Phase 1: Discovery & ASSAC MOU", 0, 4, "#475569"),
    ]

    fig, ax = plt.subplots(figsize=(8.8, 3.2), dpi=180)
    for idx, (label, start, dur, color) in enumerate(phases):
        ax.barh(idx, dur, left=start, height=0.55, color=color, edgecolor="#ffffff")
        ax.text(start + dur / 2, idx, f"W{start+1}–W{start+dur}", ha="center", va="center", color="#ffffff", fontsize=7.5, fontweight="bold")

    ax.set_yticks(range(len(phases)))
    ax.set_yticklabels([p[0] for p in phases], fontsize=8)
    ax.set_xlabel("Development Timeline (Weeks 1–36 / 9 Months)", fontsize=8.5)
    ax.set_xlim(0, 37)
    ax.axvline(28, color="#b91c1c", linestyle="--", linewidth=1.2)
    ax.text(28.3, 5.3, "Beta Validation Ready (W28)", fontsize=7.2, color="#b91c1c", fontweight="bold")
    ax.set_title("9-Month Indicative Development & Pilot Validation Roadmap", fontsize=10, fontweight="bold", color="#0d2b24")
    ax.grid(axis="x", linestyle="--", alpha=0.35)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def make_confusion_matrix_and_factors() -> tuple[Path, Path]:
    model = GeoErosionModel()
    X, y = model._generate_reference_dataset()
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof = np.zeros_like(y)
    for tr, va in skf.split(X, y):
        clf = GradientBoostingClassifier(n_estimators=100, max_depth=3, learning_rate=0.08, random_state=42)
        clf.fit(X[tr], y[tr])
        oof[va] = clf.predict(X[va])

    cm = confusion_matrix(y, oof)
    cm_img = OUT_DIR / "confusion_matrix.png"
    fig, ax = plt.subplots(figsize=(5.6, 4.2), dpi=180)
    im = ax.imshow(cm, cmap="Greens")
    ax.set_xticks(range(len(RISK_TIERS)))
    ax.set_yticks(range(len(RISK_TIERS)))
    ax.set_xticklabels(RISK_TIERS, rotation=25, ha="right", fontsize=7.5)
    ax.set_yticklabels(RISK_TIERS, fontsize=7.5)
    ax.set_xlabel("Predicted Risk Tier", fontsize=8.5)
    ax.set_ylabel("Reference Risk Tier", fontsize=8.5)
    m = model.validation_metrics
    ax.set_title(f"5-Fold CV Confusion Matrix (Acc {m['overall_accuracy']}%, κ={m['kappa_coefficient']})", fontsize=9.2, fontweight="bold")
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "#1e293b", fontsize=8, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(cm_img)
    plt.close(fig)

    # 4-panel RUSLE factor breakdown for pilot watersheds
    watersheds = [w for w in model.get_all_watersheds("2026-Q3") if w["is_pilot"]][:8]
    ids = [w["id"] for w in watersheds]
    r_vals = [w["factors"]["R"] for w in watersheds]
    ls_vals = [w["factors"]["LS"] for w in watersheds]
    ndvi_vals = [w["ndvi"] for w in watersheds]
    loss_vals = [w["soil_loss_t_ha_yr"] for w in watersheds]

    factors_img = OUT_DIR / "rusle_factors_panel.png"
    fig, axes = plt.subplots(2, 2, figsize=(8.4, 4.4), dpi=180)
    panels = [
        (axes[0, 0], r_vals, "Rainfall Erosivity (R)", "#2563eb"),
        (axes[0, 1], ls_vals, "Slope Length & Steepness (LS)", "#7c3aed"),
        (axes[1, 0], ndvi_vals, "Sentinel-2 Vegetation Cover (NDVI)", "#0f5c4d"),
        (axes[1, 1], loss_vals, "Estimated Soil Loss A (t/ha/yr)", "#d95d16"),
    ]
    for ax_p, vals, title, col in panels:
        ax_p.bar(ids, vals, color=col, alpha=0.85)
        ax_p.set_title(title, fontsize=8.5, fontweight="bold")
        ax_p.tick_params(axis="x", rotation=30, labelsize=6.8)
        ax_p.tick_params(axis="y", labelsize=7.2)
        ax_p.grid(axis="y", linestyle="--", alpha=0.3)

    fig.suptitle("Modified RUSLE Factor Breakdown Across Pilot Micro-Watersheds (2026 Q3)", fontsize=10, fontweight="bold", color="#0d2b24")
    fig.tight_layout()
    fig.savefig(factors_img)
    plt.close(fig)
    return cm_img, factors_img


if __name__ == "__main__":
    print("Generated:", make_workflow_comparison())
    print("Generated:", make_architecture_diagram())
    print("Generated:", make_gantt_timeline())
    print("Generated:", make_confusion_matrix_and_factors())
