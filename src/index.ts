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
          model_metrics: getModelMetrics(0),
          pending_tasks: 0,
          total_observations: 0,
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
        return json({ ...detail, observations: [], tasks: [] });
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

        return new Response([header, ...rows].join("\n"), {
          status: 200,
          headers: {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": `attachment; filename="assam_erosion_priority_${epoch}.csv"`,
          },
        });
      }

      return json({ detail: "Not found" }, 404);
    } catch (err) {
      console.error(JSON.stringify({ level: "error", path: pathname, message: String(err) }));
      return json({ detail: "Internal server error" }, 500);
    }
  },
} satisfies ExportedHandler<Env>;
