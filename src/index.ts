import {
  EPOCH_LABELS,
  EPOCHS,
  RISK_TIERS,
  getAllWatersheds,
  getModelMetrics,
  getWatershedTimeseries,
} from "./rusle";

function json(data: unknown, status = 200, extraHeaders: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      ...extraHeaders,
    },
  });
}

async function logAudit(db: D1Database, actor: string, action: string, target: string): Promise<void> {
  const now = new Date().toISOString();
  await db
    .prepare("INSERT INTO audit_logs (actor, action, target, created_at) VALUES (?, ?, ?, ?)")
    .bind(actor, action, target, now)
    .run();
}

async function getExtraCalibrationCount(db: D1Database): Promise<number> {
  const row = await db.prepare("SELECT COUNT(*) AS cnt FROM field_observations").first<{ cnt: number }>();
  return Math.max(0, (row?.cnt ?? 2) - 2);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const { pathname, searchParams } = url;

    if (!pathname.startsWith("/api/")) {
      return env.ASSETS.fetch(request);
    }

    try {
      // GET /api/overview
      if (pathname === "/api/overview" && request.method === "GET") {
        const epoch = searchParams.get("epoch") ?? "2026-Q3";
        const watersheds = getAllWatersheds(epoch);
        const highRisk = watersheds.filter((w) => w.risk_tier === "High" || w.risk_tier === "Very High");
        const highRiskArea = Number(highRisk.reduce((s, w) => s + w.area_ha, 0).toFixed(1));
        const totalArea = Number(watersheds.reduce((s, w) => s + w.area_ha, 0).toFixed(1));
        const affectedPop = highRisk.reduce((s, w) => s + w.population, 0);
        const districts = Array.from(new Set(watersheds.map((w) => w.district))).sort();
        const worseningCount = watersheds.filter((w) => w.bfast_trend === "Worsening").length;
        const tierDist = Object.fromEntries(
          RISK_TIERS.map((t) => [t, watersheds.filter((w) => w.risk_tier === t).length])
        );

        const extraCal = await getExtraCalibrationCount(env.DB);
        const pendingRow = await env.DB.prepare("SELECT COUNT(*) AS cnt FROM field_tasks WHERE status != 'Verified'").first<{ cnt: number }>();
        const obsRow = await env.DB.prepare("SELECT COUNT(*) AS cnt FROM field_observations").first<{ cnt: number }>();

        return json({
          epoch,
          epoch_label: EPOCH_LABELS[epoch] ?? epoch,
          epochs: EPOCHS.map((id) => ({ id, label: EPOCH_LABELS[id] })),
          total_watersheds: watersheds.length,
          total_area_ha: totalArea,
          high_risk_count: highRisk.length,
          high_risk_area_ha: highRiskArea,
          affected_population: affectedPop,
          districts_count: districts.length,
          districts,
          worsening_count: worseningCount,
          tier_distribution: tierDist,
          model_metrics: getModelMetrics(extraCal),
          pending_tasks: pendingRow?.cnt ?? 0,
          total_observations: obsRow?.cnt ?? 0,
        });
      }

      // GET /api/watersheds
      if (pathname === "/api/watersheds" && request.method === "GET") {
        const epoch = searchParams.get("epoch") ?? "2026-Q3";
        const district = searchParams.get("district") ?? "All";
        const riskTier = searchParams.get("risk_tier") ?? "All";
        const pilotOnly = searchParams.get("pilot_only") === "true";
        const search = (searchParams.get("search") ?? "").trim().toLowerCase();

        let watersheds = getAllWatersheds(epoch);
        if (district !== "All") watersheds = watersheds.filter((w) => w.district === district);
        if (riskTier !== "All") watersheds = watersheds.filter((w) => w.risk_tier === riskTier);
        if (pilotOnly) watersheds = watersheds.filter((w) => w.is_pilot);
        if (search) {
          watersheds = watersheds.filter(
            (w) =>
              w.name.toLowerCase().includes(search) ||
              w.district.toLowerCase().includes(search) ||
              w.block.toLowerCase().includes(search) ||
              w.id.toLowerCase().includes(search)
          );
        }
        return json({ epoch, count: watersheds.length, watersheds });
      }

      // GET /api/watersheds/:id
      if (pathname.startsWith("/api/watersheds/") && request.method === "GET") {
        const wsId = decodeURIComponent(pathname.slice("/api/watersheds/".length));
        const detail = getWatershedTimeseries(wsId);
        if (!detail) return json({ detail: "Watershed not found" }, 404);

        const obsRows = await env.DB.prepare("SELECT * FROM field_observations WHERE watershed_id = ? ORDER BY id DESC")
          .bind(wsId)
          .all();
        const taskRows = await env.DB.prepare("SELECT * FROM field_tasks WHERE watershed_id = ? ORDER BY id DESC")
          .bind(wsId)
          .all();

        const observations = (obsRows.results ?? []).map((r: Record<string, unknown>) => ({
          ...r,
          erosion_types: JSON.parse(String(r.erosion_types || "[]")),
          synced_offline: Boolean(r.synced_offline),
        }));

        return json({
          ...detail,
          observations,
          tasks: taskRows.results ?? [],
        });
      }

      // GET /api/export/geojson
      if (pathname === "/api/export/geojson" && request.method === "GET") {
        const epoch = searchParams.get("epoch") ?? "2026-Q3";
        const district = searchParams.get("district") ?? "All";
        let watersheds = getAllWatersheds(epoch);
        if (district !== "All") watersheds = watersheds.filter((w) => w.district === district);

        const features = watersheds.map((w) => ({
          type: "Feature",
          geometry: { type: "Polygon", coordinates: [w.polygon.map((pt) => [pt[1], pt[0]])] },
          properties: {
            id: w.id,
            name: w.name,
            district: w.district,
            block: w.block,
            priority_rank: w.priority_rank,
            risk_tier: w.risk_tier,
            risk_score: w.risk_score,
            soil_loss_t_ha_yr: w.soil_loss_t_ha_yr,
            ndvi: w.ndvi,
            bfast_trend: w.bfast_trend,
            epoch: w.epoch,
          },
        }));

        await logAudit(env.DB, "Dept. Planner", "EXPORT_GEOJSON", `${epoch} (${district})`);
        return json(
          { type: "FeatureCollection", name: `Assam_Erosion_Risk_${epoch}`, features },
          200,
          { "Content-Disposition": `attachment; filename="assam_erosion_risk_${epoch}.geojson"` }
        );
      }

      // GET /api/export/csv
      if (pathname === "/api/export/csv" && request.method === "GET") {
        const epoch = searchParams.get("epoch") ?? "2026-Q3";
        const district = searchParams.get("district") ?? "All";
        let watersheds = getAllWatersheds(epoch);
        if (district !== "All") watersheds = watersheds.filter((w) => w.district === district);

        const header = "Priority Rank,Watershed ID,Name,District,Block,Pilot,Area (ha),Population,Risk Tier,Risk Score,Soil Loss (t/ha/yr),R,K,LS,C,P,NDVI,BFAST Trend";
        const rows = watersheds.map((w) => {
          const f = w.factors;
          return [
            w.priority_rank,
            w.id,
            `"${w.name}"`,
            `"${w.district}"`,
            `"${w.block}"`,
            w.is_pilot,
            w.area_ha,
            w.population,
            w.risk_tier,
            w.risk_score,
            w.soil_loss_t_ha_yr,
            f.R,
            f.K,
            f.LS,
            f.C,
            f.P,
            w.ndvi,
            w.bfast_trend,
          ].join(",");
        });

        await logAudit(env.DB, "Dept. Planner", "EXPORT_CSV", `${epoch} (${district})`);
        return new Response([header, ...rows].join("\n"), {
          status: 200,
          headers: {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": `attachment; filename="assam_erosion_priority_${epoch}.csv"`,
          },
        });
      }

      // GET/POST /api/tasks
      if (pathname === "/api/tasks" && request.method === "GET") {
        const res = await env.DB.prepare("SELECT * FROM field_tasks ORDER BY id DESC").all();
        return json({ tasks: res.results ?? [] });
      }

      if (pathname === "/api/tasks" && request.method === "POST") {
        const body = (await request.json()) as {
          watershed_id: string;
          assigned_to: string;
          priority: string;
          notes?: string;
        };
        const detail = getWatershedTimeseries(body.watershed_id);
        if (!detail) return json({ detail: "Watershed not found" }, 404);

        const now = new Date().toISOString();
        const insert = await env.DB.prepare(
          "INSERT INTO field_tasks (watershed_id, watershed_name, district, assigned_to, priority, notes, status, created_at) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)"
        )
          .bind(body.watershed_id, detail.name, detail.district, body.assigned_to, body.priority, body.notes ?? "", now)
          .run();

        await logAudit(env.DB, "Dept. Planner", "CREATE_FIELD_TASK", `${body.watershed_id} -> ${body.assigned_to}`);
        const created = await env.DB.prepare("SELECT * FROM field_tasks WHERE id = ?")
          .bind(insert.meta.last_row_id)
          .first();
        return json({ task: created }, 201);
      }

      // GET/POST /api/observations
      if (pathname === "/api/observations" && request.method === "GET") {
        const wsId = searchParams.get("watershed_id");
        const res = wsId
          ? await env.DB.prepare("SELECT * FROM field_observations WHERE watershed_id = ? ORDER BY id DESC").bind(wsId).all()
          : await env.DB.prepare("SELECT * FROM field_observations ORDER BY id DESC").all();

        const observations = (res.results ?? []).map((r: Record<string, unknown>) => ({
          ...r,
          erosion_types: JSON.parse(String(r.erosion_types || "[]")),
          synced_offline: Boolean(r.synced_offline),
        }));
        return json({ observations });
      }

      if (pathname === "/api/observations" && request.method === "POST") {
        const body = (await request.json()) as {
          watershed_id: string;
          officer_name: string;
          lat: number;
          lon: number;
          erosion_types: string[];
          observed_severity: string;
          notes?: string;
          photo_name?: string;
          synced_offline?: boolean;
        };
        const detail = getWatershedTimeseries(body.watershed_id);
        if (!detail) return json({ detail: "Watershed not found" }, 404);

        const now = new Date().toISOString();
        const insert = await env.DB.prepare(
          "INSERT INTO field_observations (watershed_id, officer_name, lat, lon, erosion_types, observed_severity, notes, photo_name, synced_offline, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        )
          .bind(
            body.watershed_id,
            body.officer_name,
            body.lat,
            body.lon,
            JSON.stringify(body.erosion_types ?? ["Sheet Erosion"]),
            body.observed_severity,
            body.notes ?? "",
            body.photo_name ?? "",
            body.synced_offline ? 1 : 0,
            now
          )
          .run();

        await env.DB.prepare("UPDATE field_tasks SET status = 'Verified' WHERE watershed_id = ? AND status != 'Verified'")
          .bind(body.watershed_id)
          .run();
        await logAudit(env.DB, body.officer_name, "SUBMIT_OBSERVATION", `${body.watershed_id} (${body.observed_severity})`);

        const created = (await env.DB.prepare("SELECT * FROM field_observations WHERE id = ?")
          .bind(insert.meta.last_row_id)
          .first()) as Record<string, unknown>;
        const extraCal = await getExtraCalibrationCount(env.DB);

        return json(
          {
            observation: {
              ...created,
              erosion_types: JSON.parse(String(created?.erosion_types || "[]")),
              synced_offline: Boolean(created?.synced_offline),
            },
            model_metrics: getModelMetrics(extraCal),
          },
          201
        );
      }

      // GET /api/audit-logs
      if (pathname === "/api/audit-logs" && request.method === "GET") {
        const res = await env.DB.prepare("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 20").all();
        return json({ logs: res.results ?? [] });
      }

      return json({ detail: "Not found" }, 404);
    } catch (err) {
      console.error(JSON.stringify({ level: "error", path: pathname, message: String(err) }));
      return json({ detail: "Internal server error" }, 500);
    }
  },
} satisfies ExportedHandler<Env>;
