"""End-to-end verification tests for GeoErosion AI backend, RUSLE-GBDT engine, and SQLite persistence."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import init_db
from app.main import (
    ObservationCreate,
    TaskCreate,
    api_create_observation,
    api_create_task,
    export_csv,
    export_geojson,
    get_overview,
    get_watershed_detail,
    get_watersheds,
)


class TestGeoErosionAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_db()

    def test_overview_and_metrics(self) -> None:
        data = get_overview(epoch="2026-Q3")
        self.assertEqual(data["total_watersheds"], 24)
        self.assertGreaterEqual(data["model_metrics"]["kappa_coefficient"], 0.70)
        self.assertGreaterEqual(data["model_metrics"]["overall_accuracy"], 80.0)
        self.assertGreaterEqual(data["model_metrics"]["high_risk_recall"], 85.0)

    def test_watersheds_filter_and_detail(self) -> None:
        data = get_watersheds(epoch="2026-Q3", district="Kamrup Rural", risk_tier="All", pilot_only=True, search="")
        self.assertEqual(data["count"], 4)
        ws_id = data["watersheds"][0]["id"]

        detail = get_watershed_detail(ws_id)
        self.assertEqual(len(detail["timeseries"]), 4)
        self.assertIn("R", detail["factors"])

    def test_exports_geojson_and_csv(self) -> None:
        geo_resp = export_geojson(epoch="2026-Q3", district="All")
        fc = json.loads(geo_resp.body.decode("utf-8"))
        self.assertEqual(fc["type"], "FeatureCollection")
        self.assertEqual(len(fc["features"]), 24)

        csv_resp = export_csv(epoch="2026-Q3", district="All")
        self.assertEqual(csv_resp.status_code, 200)

    def test_task_and_observation_recalibration_loop(self) -> None:
        task_res = api_create_task(
            TaskCreate(
                watershed_id="WS-GLP-01",
                assigned_to="Test Officer",
                priority="High",
                notes="Automated verification test",
            )
        )
        self.assertEqual(task_res["task"]["watershed_id"], "WS-GLP-01")

        obs_res = api_create_observation(
            ObservationCreate(
                watershed_id="WS-GLP-01",
                officer_name="Test Officer",
                lat=25.98,
                lon=90.73,
                erosion_types=["Rill Erosion"],
                observed_severity="High",
                notes="Verified during test",
                photo_name="test.jpg",
                synced_offline=True,
            )
        )
        self.assertGreaterEqual(obs_res["model_metrics"]["field_calibration_samples"], 1)


if __name__ == "__main__":
    unittest.main()
