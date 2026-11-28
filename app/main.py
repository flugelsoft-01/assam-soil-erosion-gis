"""FastAPI application for GeoErosion AI — Assam Soil Erosion Risk Mapping & Monitoring."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.database import (
    create_observation,
    create_task,
    init_db,
    list_audit_logs,
    list_observations,
    list_tasks,
    log_audit,
)
from app.rusle_engine import EPOCH_LABELS, EPOCHS, RISK_TIERS, GeoErosionModel

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="GeoErosion AI — Assam Soil Conservation Platform",
    description="NESFIC-D-07 Soil Erosion Risk Mapping & Monitoring Prototype",
    version="1.0.0",
)

model = GeoErosionModel()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class TaskCreate(BaseModel):
    watershed_id: str
    assigned_to: str = Field(..., min_length=2, max_length=120)
    priority: str = Field(..., pattern="^(Negligible|Low|Moderate|High|Very High)$")
    notes: str = ""


class ObservationCreate(BaseModel):
    watershed_id: str
    officer_name: str = Field(..., min_length=2, max_length=120)
    lat: float
    lon: float
    erosion_types: list[str] = Field(..., min_length=1)
    observed_severity: str = Field(..., pattern="^(Negligible|Low|Moderate|High|Very High)$")
    notes: str = ""
    photo_name: str = ""
    synced_offline: bool = False


@app.get("/api/overview")
def get_overview(epoch: str = Query("2026-Q3")) -> dict[str, Any]:
    watersheds = model.get_all_watersheds(epoch)
    high_risk = [w for w in watersheds if w["risk_tier"] in ("High", "Very High")]
    high_risk_area = round(sum(w["area_ha"] for w in high_risk), 1)
    total_area = round(sum(w["area_ha"] for w in watersheds), 1)
    affected_pop = sum(w["population"] for w in high_risk)
    districts = sorted({w["district"] for w in watersheds})
    worsening_count = sum(1 for w in watersheds if w["bfast_trend"] == "Worsening")

    tier_counts = {tier: sum(1 for w in watersheds if w["risk_tier"] == tier) for tier in RISK_TIERS}

    return {
        "epoch": epoch,
        "epoch_label": EPOCH_LABELS.get(epoch, epoch),
        "epochs": [{"id": e, "label": EPOCH_LABELS[e]} for e in EPOCHS],
        "total_watersheds": len(watersheds),
        "total_area_ha": total_area,
        "high_risk_count": len(high_risk),
        "high_risk_area_ha": high_risk_area,
        "affected_population": affected_pop,
        "districts_count": len(districts),
        "districts": districts,
        "worsening_count": worsening_count,
        "tier_distribution": tier_counts,
        "model_metrics": model.validation_metrics,
        "pending_tasks": sum(1 for t in list_tasks() if t["status"] != "Verified"),
        "total_observations": len(list_observations()),
    }


@app.get("/api/watersheds")
def get_watersheds(
    epoch: str = Query("2026-Q3"),
    district: str = Query("All"),
    risk_tier: str = Query("All"),
    pilot_only: bool = Query(False),
    search: str = Query(""),
) -> dict[str, Any]:
    watersheds = model.get_all_watersheds(epoch)
    if district != "All":
        watersheds = [w for w in watersheds if w["district"] == district]
    if risk_tier != "All":
        watersheds = [w for w in watersheds if w["risk_tier"] == risk_tier]
    if pilot_only:
        watersheds = [w for w in watersheds if w["is_pilot"]]
    if search.strip():
        q = search.strip().lower()
        watersheds = [
            w for w in watersheds
            if q in w["name"].lower() or q in w["district"].lower() or q in w["block"].lower() or q in w["id"].lower()
        ]
    return {"epoch": epoch, "count": len(watersheds), "watersheds": watersheds}


@app.get("/api/watersheds/{watershed_id}")
def get_watershed_detail(watershed_id: str) -> dict[str, Any]:
    detail = model.get_watershed_timeseries(watershed_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Watershed not found")
    detail["observations"] = list_observations(watershed_id)
    detail["tasks"] = [t for t in list_tasks() if t["watershed_id"] == watershed_id]
    return detail


@app.get("/api/export/geojson")
def export_geojson(epoch: str = Query("2026-Q3"), district: str = Query("All")) -> Response:
    watersheds = model.get_all_watersheds(epoch)
    if district != "All":
        watersheds = [w for w in watersheds if w["district"] == district]

    features = []
    for w in watersheds:
        # GeoJSON expects [lon, lat]
        ring = [[pt[1], pt[0]] for pt in w["polygon"]]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": {
                    "id": w["id"],
                    "name": w["name"],
                    "district": w["district"],
                    "block": w["block"],
                    "priority_rank": w["priority_rank"],
                    "risk_tier": w["risk_tier"],
                    "risk_score": w["risk_score"],
                    "soil_loss_t_ha_yr": w["soil_loss_t_ha_yr"],
                    "ndvi": w["ndvi"],
                    "bfast_trend": w["bfast_trend"],
                    "epoch": w["epoch"],
                },
            }
        )

    fc = {"type": "FeatureCollection", "name": f"Assam_Erosion_Risk_{epoch}", "features": features}
    log_audit("Dept. Planner", "EXPORT_GEOJSON", f"{epoch} ({district})")
    return JSONResponse(
        content=fc,
        headers={"Content-Disposition": f'attachment; filename="assam_erosion_risk_{epoch}.geojson"'},
    )


@app.get("/api/export/csv")
def export_csv(epoch: str = Query("2026-Q3"), district: str = Query("All")) -> StreamingResponse:
    watersheds = model.get_all_watersheds(epoch)
    if district != "All":
        watersheds = [w for w in watersheds if w["district"] == district]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Priority Rank", "Watershed ID", "Name", "District", "Block", "Pilot",
        "Area (ha)", "Population", "Risk Tier", "Risk Score", "Soil Loss (t/ha/yr)",
        "R", "K", "LS", "C", "P", "NDVI", "BFAST Trend",
    ])
    for w in watersheds:
        f = w["factors"]
        writer.writerow([
            w["priority_rank"], w["id"], w["name"], w["district"], w["block"], w["is_pilot"],
            w["area_ha"], w["population"], w["risk_tier"], w["risk_score"], w["soil_loss_t_ha_yr"],
            f["R"], f["K"], f["LS"], f["C"], f["P"], w["ndvi"], w["bfast_trend"],
        ])
    buf.seek(0)
    log_audit("Dept. Planner", "EXPORT_CSV", f"{epoch} ({district})")
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="assam_erosion_priority_{epoch}.csv"'},
    )


@app.get("/api/tasks")
def api_list_tasks() -> dict[str, Any]:
    return {"tasks": list_tasks()}


@app.post("/api/tasks", status_code=201)
def api_create_task(payload: TaskCreate) -> dict[str, Any]:
    detail = model.get_watershed_timeseries(payload.watershed_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Watershed not found")
    task = create_task(
        watershed_id=payload.watershed_id,
        watershed_name=detail["name"],
        district=detail["district"],
        assigned_to=payload.assigned_to,
        priority=payload.priority,
        notes=payload.notes,
    )
    return {"task": task}


@app.get("/api/observations")
def api_list_observations(watershed_id: str | None = None) -> dict[str, Any]:
    return {"observations": list_observations(watershed_id)}


@app.post("/api/observations", status_code=201)
def api_create_observation(payload: ObservationCreate) -> dict[str, Any]:
    detail = model.get_watershed_timeseries(payload.watershed_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Watershed not found")

    obs = create_observation(
        watershed_id=payload.watershed_id,
        officer_name=payload.officer_name,
        lat=payload.lat,
        lon=payload.lon,
        erosion_types=payload.erosion_types,
        observed_severity=payload.observed_severity,
        notes=payload.notes,
        photo_name=payload.photo_name,
        synced_offline=payload.synced_offline,
    )

    # Feed observation into ML calibration loop
    f = detail["factors"]
    updated_metrics = model.add_field_calibration({
        "r_factor": f["R"],
        "k_factor": f["K"],
        "ls_factor": f["LS"],
        "c_factor": f["C"],
        "p_factor": f["P"],
        "ndvi": detail["ndvi"],
        "slope_deg": detail["slope_deg"],
        "observed_tier": payload.observed_severity,
    })

    return {"observation": obs, "model_metrics": updated_metrics}


@app.get("/api/audit-logs")
def api_audit_logs() -> dict[str, Any]:
    return {"logs": list_audit_logs()}


# Serve static frontend at root
STATIC_DIR.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
