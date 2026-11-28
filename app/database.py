"""SQLite persistence for field verification tasks, observations, and audit logs."""

from __future__ import annotations

from contextlib import contextmanager
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(__file__).resolve().parent.parent / "geoerosion.db"


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS field_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                watershed_id TEXT NOT NULL,
                watershed_name TEXT NOT NULL,
                district TEXT NOT NULL,
                assigned_to TEXT NOT NULL,
                priority TEXT NOT NULL,
                notes TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS field_observations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                watershed_id TEXT NOT NULL,
                officer_name TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                erosion_types TEXT NOT NULL,
                observed_severity TEXT NOT NULL,
                notes TEXT DEFAULT '',
                photo_name TEXT DEFAULT '',
                synced_offline INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                target TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        # Seed initial realistic pilot tasks & observations if empty
        count = conn.execute("SELECT COUNT(*) FROM field_tasks").fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            seed_tasks = [
                ("WS-KBA-01", "Diphu-Lumding Hill Slope", "Karbi Anglong", "B. Teron (Block Officer, Diphu)", "Very High", "Inspect active jhum gullies along ridge sector B; verify check-dam feasibility.", "Pending", now),
                ("WS-KMR-02", "Boko-Singra Upland", "Kamrup Rural", "R. Rabha (Field Officer, Boko)", "High", "Verify post-monsoon rill erosion and contour bunding status.", "In Progress", now),
                ("WS-GLP-01", "Dudhnoi-Krishnai Sub-Basin", "Goalpara", "M. Sangma (Block Officer, Dudhnoi)", "High", "Assess foothill sheet erosion near agricultural terraces.", "Pending", now),
            ]
            conn.executemany(
                "INSERT INTO field_tasks (watershed_id, watershed_name, district, assigned_to, priority, notes, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                seed_tasks,
            )

        obs_count = conn.execute("SELECT COUNT(*) FROM field_observations").fetchone()[0]
        if obs_count == 0:
            now = datetime.now(timezone.utc).isoformat()
            seed_obs = [
                ("WS-KMR-01", "D. Kalita (Soil Conservation Dept.)", 25.9512, 91.3841, json.dumps(["Rill Erosion", "Bare Soil"]), "High", "Observed 30-45cm deep rills along steep footpath; sparse grass cover.", "kulsi_rill_01.jpg", 0, now),
                ("WS-KBA-01", "B. Teron (Block Officer, Diphu)", 25.8421, 93.4318, json.dumps(["Gully Erosion", "Sheet Erosion"]), "Very High", "Severe gully headcutting after recent monsoon spell; immediate vegetative barrier recommended.", "diphu_gully_02.jpg", 1, now),
            ]
            conn.executemany(
                "INSERT INTO field_observations (watershed_id, officer_name, lat, lon, erosion_types, observed_severity, notes, photo_name, synced_offline, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                seed_obs,
            )


def log_audit(actor: str, action: str, target: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO audit_logs (actor, action, target, created_at) VALUES (?, ?, ?, ?)",
            (actor, action, target, now),
        )


def list_tasks() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM field_tasks ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def create_task(watershed_id: str, watershed_name: str, district: str, assigned_to: str, priority: str, notes: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO field_tasks (watershed_id, watershed_name, district, assigned_to, priority, notes, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)",
            (watershed_id, watershed_name, district, assigned_to, priority, notes, now),
        )
        row = conn.execute("SELECT * FROM field_tasks WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_audit("Dept. Planner", "CREATE_FIELD_TASK", f"{watershed_id} -> {assigned_to}")
    return dict(row)


def list_observations(watershed_id: str | None = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if watershed_id:
            rows = conn.execute("SELECT * FROM field_observations WHERE watershed_id = ? ORDER BY id DESC", (watershed_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM field_observations ORDER BY id DESC").fetchall()
        results = []
        for r in rows:
            item = dict(r)
            item["erosion_types"] = json.loads(item["erosion_types"])
            item["synced_offline"] = bool(item["synced_offline"])
            results.append(item)
        return results


def create_observation(
    watershed_id: str,
    officer_name: str,
    lat: float,
    lon: float,
    erosion_types: list[str],
    observed_severity: str,
    notes: str,
    photo_name: str = "",
    synced_offline: bool = False,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO field_observations
            (watershed_id, officer_name, lat, lon, erosion_types, observed_severity, notes, photo_name, synced_offline, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (watershed_id, officer_name, lat, lon, json.dumps(erosion_types), observed_severity, notes, photo_name, int(synced_offline), now),
        )
        # Also mark matching pending tasks as Verified
        conn.execute(
            "UPDATE field_tasks SET status = 'Verified' WHERE watershed_id = ? AND status != 'Verified'",
            (watershed_id,),
        )
        row = conn.execute("SELECT * FROM field_observations WHERE id = ?", (cur.lastrowid,)).fetchone()
    log_audit(officer_name, "SUBMIT_OBSERVATION", f"{watershed_id} ({observed_severity})")
    item = dict(row)
    item["erosion_types"] = json.loads(item["erosion_types"])
    item["synced_offline"] = bool(item["synced_offline"])
    return item


def list_audit_logs(limit: int = 20) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
