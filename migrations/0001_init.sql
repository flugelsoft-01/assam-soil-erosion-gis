-- D1 Schema for GeoErosion AI (NESFIC-D-07)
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

-- Seed initial pilot tasks
INSERT INTO field_tasks (watershed_id, watershed_name, district, assigned_to, priority, notes, status, created_at)
VALUES
    ('WS-KBA-01', 'Diphu-Lumding Hill Slope', 'Karbi Anglong', 'B. Teron (Block Officer, Diphu)', 'Very High', 'Inspect active jhum gullies along ridge sector B; verify check-dam feasibility.', 'Pending', '2026-11-26T00:00:00Z'),
    ('WS-KMR-02', 'Boko-Singra Upland', 'Kamrup Rural', 'R. Rabha (Field Officer, Boko)', 'High', 'Verify post-monsoon rill erosion and contour bunding status.', 'In Progress', '2026-11-26T00:00:00Z'),
    ('WS-GLP-01', 'Dudhnoi-Krishnai Sub-Basin', 'Goalpara', 'M. Sangma (Block Officer, Dudhnoi)', 'High', 'Assess foothill sheet erosion near agricultural terraces.', 'Pending', '2026-11-26T00:00:00Z');

-- Seed initial ground-truth observations
INSERT INTO field_observations (watershed_id, officer_name, lat, lon, erosion_types, observed_severity, notes, photo_name, synced_offline, created_at)
VALUES
    ('WS-KMR-01', 'D. Kalita (Soil Conservation Dept.)', 25.9512, 91.3841, '["Rill Erosion","Bare Soil"]', 'High', 'Observed 30-45cm deep rills along steep footpath; sparse grass cover.', 'kulsi_rill_01.jpg', 0, '2026-11-26T00:00:00Z'),
    ('WS-KBA-01', 'B. Teron (Block Officer, Diphu)', 25.8421, 93.4318, '["Gully Erosion","Sheet Erosion"]', 'Very High', 'Severe gully headcutting after recent monsoon spell; immediate vegetative barrier recommended.', 'diphu_gully_02.jpg', 1, '2026-11-26T00:00:00Z');
