import json
import math
import time
import requests
import numpy as np
import pandas as pd
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.stats import spearmanr

HEADERS = {"User-Agent": "TEDUH-FLOW-IYIEC2027/1.0 (mailto:salman@president.ac.id)"}
BASE_DIR = r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow"

HUBS = [
    {"id": "TNA", "name": "Stasiun Tanah Abang", "city": "Jakarta Pusat", "lat": -6.1856, "lon": 106.8109, "bpbd_zone": 0.72},
    {"id": "MGR", "name": "Stasiun Manggarai", "city": "Jakarta Selatan", "lat": -6.2099, "lon": 106.8502, "bpbd_zone": 0.88},
    {"id": "KML", "name": "Simpul Kampung Melayu-Cawang", "city": "Jakarta Timur", "lat": -6.2244, "lon": 106.8668, "bpbd_zone": 0.94},
]

# Engineering parameters synced 1:1 with Nayla (Architecture) & Nada (Environmental Engineering)
# Width (m), CAPEX per 100m (million IDR), OPEX/yr per 100m (million IDR), runoff C_TF, effective green-blue share
TIPOLOGI = {
    "Tipe A": {"width_m": 1.8, "capex_jt": 275.0, "opex_jt": 18.0, "c_tf": 0.35, "albedo": 0.40, "bg_share": 0.40},
    "Tipe B": {"width_m": 2.8, "capex_jt": 395.0, "opex_jt": 24.0, "c_tf": 0.35, "albedo": 0.45, "bg_share": 0.65},
    "Tipe C": {"width_m": 4.0, "capex_jt": 560.0, "opex_jt": 32.0, "c_tf": 0.35, "albedo": 0.50, "bg_share": 0.75},
}
BASELINE_BETON = {"width_m": 2.8, "capex_jt": 220.0, "opex_jt": 9.0, "c_konv": 0.90}
RAIN_INTENSITY_MM_H = 100.0  # SNI 2415:2016 / Nada Bagian 2.1
SUBBASE_DEPTH_M = 0.30       # Nada Bagian 2.1
POROSITY_N = 0.35            # Nada Bagian 2.1


def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def fetch_nasa_power():
    print("[1/4] Fetching real NASA POWER daily climate data (2021-2025) for Jakarta hubs...")
    climate = {}
    for h in HUBS:
        url = "https://power.larc.nasa.gov/api/temporal/daily/point"
        params = {
            "parameters": "T2M,T2M_MAX,PRECTOTCORR,ALLSKY_SFC_SW_DWN,RH2M",
            "community": "RE",
            "longitude": h["lon"],
            "latitude": h["lat"],
            "start": "20210101",
            "end": "20251231",
            "format": "JSON",
        }
        r = requests.get(url, params=params, headers=HEADERS, timeout=30)
        r.raise_for_status()
        props = r.json()["properties"]["parameter"]
        df = pd.DataFrame(props)
        df = df.replace(-999.0, np.nan).dropna()
        climate[h["id"]] = {
            "hub_name": h["name"],
            "n_days": int(len(df)),
            "period": "2021-01-01 to 2025-12-31",
            "t2m_mean_c": round(float(df["T2M"].mean()), 2),
            "t2m_max_mean_c": round(float(df["T2M_MAX"].mean()), 2),
            "t2m_max_p95_c": round(float(df["T2M_MAX"].quantile(0.95)), 2),
            "t2m_max_abs_c": round(float(df["T2M_MAX"].max()), 2),
            "rh2m_mean_pct": round(float(df["RH2M"].mean()), 2),
            "solar_mean_kwh_m2_day": round(float(df["ALLSKY_SFC_SW_DWN"].mean()), 2),
            "solar_p90_kwh_m2_day": round(float(df["ALLSKY_SFC_SW_DWN"].quantile(0.90)), 2),
            "days_solar_gt_6": int((df["ALLSKY_SFC_SW_DWN"] > 6.0).sum()),
            "annual_rain_mm": round(float(df["PRECTOTCORR"].sum() / 5.0), 1),
            "rain_max_daily_mm": round(float(df["PRECTOTCORR"].max()), 1),
            "days_rain_gt_20mm": int((df["PRECTOTCORR"] >= 20.0).sum()),
            "days_rain_gt_50mm": int((df["PRECTOTCORR"] >= 50.0).sum()),
            "days_rain_gt_100mm": int((df["PRECTOTCORR"] >= 100.0).sum()),
        }
        print(f"  {h['id']}: {len(df)} days | Tmax_P95={climate[h['id']]['t2m_max_p95_c']}C | MaxRain={climate[h['id']]['rain_max_daily_mm']}mm/day | >=50mm days={climate[h['id']]['days_rain_gt_50mm']}")
        time.sleep(0.4)
    return climate


def fetch_osm_hub(hub, radius_m=550):
    overpass_urls = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.openstreetmap.ru/api/interpreter",
    ]
    query = f"""
    [out:json][timeout:30];
    (
      way["highway"~"^(primary|secondary|tertiary|residential|pedestrian|footway|living_street|unclassified)$"](around:{radius_m},{hub['lat']},{hub['lon']});
      node["highway"="bus_stop"](around:{radius_m},{hub['lat']},{hub['lon']});
      node["public_transport"~"^(platform|stop_position|station)$"](around:{radius_m},{hub['lat']},{hub['lon']});
      node["railway"~"^(station|halt)$"](around:{radius_m},{hub['lat']},{hub['lon']});
      way["building"](around:{radius_m},{hub['lat']},{hub['lon']});
      way["leisure"~"^(park|garden)$"](around:{radius_m},{hub['lat']},{hub['lon']});
      way["landuse"~"^(grass|forest|recreation_ground|meadow)$"](around:{radius_m},{hub['lat']},{hub['lon']});
      node["natural"="tree"](around:{radius_m},{hub['lat']},{hub['lon']});
    );
    out body;
    >;
    out skel qt;
    """
    last_err = None
    for u in overpass_urls:
        try:
            r = requests.post(u, data={"data": query}, headers=HEADERS, timeout=35)
            if r.status_code == 200:
                return r.json()
            last_err = f"HTTP {r.status_code}"
        except Exception as e:
            last_err = str(e)
        time.sleep(1.0)
    raise RuntimeError(f"Overpass failed for {hub['id']}: {last_err}")


def process_osm_corridors():
    print("[2/4] Fetching real OpenStreetMap networks, buildings, trees & transit stops...")
    all_corridors = []
    hub_stats = {}

    for hub in HUBS:
        data = fetch_osm_hub(hub, radius_m=550)
        nodes = {}
        transit_pts = [(hub["lat"], hub["lon"])]
        tree_pts = []
        building_centers = []
        green_centers = []
        road_ways = []

        for el in data.get("elements", []):
            if el["type"] == "node":
                nodes[el["id"]] = (el["lat"], el["lon"])
                tags = el.get("tags", {})
                if tags.get("highway") == "bus_stop" or tags.get("public_transport") in ("platform", "stop_position", "station") or tags.get("railway") in ("station", "halt"):
                    transit_pts.append((el["lat"], el["lon"]))
                if tags.get("natural") == "tree":
                    tree_pts.append((el["lat"], el["lon"]))

        for el in data.get("elements", []):
            if el["type"] == "way":
                tags = el.get("tags", {})
                nds = [nodes[nid] for nid in el.get("nodes", []) if nid in nodes]
                if len(nds) < 2:
                    continue
                clat = sum(p[0] for p in nds) / len(nds)
                clon = sum(p[1] for p in nds) / len(nds)
                if "building" in tags:
                    building_centers.append((clat, clon))
                elif tags.get("leisure") in ("park", "garden") or tags.get("landuse") in ("grass", "forest", "recreation_ground", "meadow"):
                    green_centers.append((clat, clon))
                elif "highway" in tags:
                    # Compute real way length & bearing (for E-W vs N-S street canyon solar exposure!)
                    seg_len = sum(haversine_m(nds[i][0], nds[i][1], nds[i + 1][0], nds[i + 1][1]) for i in range(len(nds) - 1))
                    if seg_len < 65.0:
                        continue
                    dlat = nds[-1][0] - nds[0][0]
                    dlon = (nds[-1][1] - nds[0][1]) * math.cos(math.radians(clat))
                    angle_deg = abs(math.degrees(math.atan2(dlat, dlon))) % 180.0
                    # 0 or 180 deg = East-West (higher midday/afternoon solar exposure in tropical street canyons)
                    ew_factor = abs(math.cos(math.radians(angle_deg)))
                    road_ways.append({
                        "osm_id": el["id"],
                        "name": tags.get("name") or f"Ruas {tags.get('highway','lokal').title()} #{el['id']}",
                        "highway": tags.get("highway"),
                        "length_m": seg_len,
                        "lat": clat,
                        "lon": clon,
                        "ew_factor": ew_factor,
                    })

        # Deduplicate by street name within each hub (keep longest/named segments, up to 20 per hub = 60 real segments)
        named = {}
        unnamed = []
        for rw in road_ways:
            if not rw["name"].startswith("Ruas "):
                if rw["name"] not in named or rw["length_m"] > named[rw["name"]]["length_m"]:
                    named[rw["name"]] = rw
            else:
                unnamed.append(rw)
        selected = sorted(named.values(), key=lambda x: x["length_m"], reverse=True)[:16]
        if len(selected) < 20:
            selected += sorted(unnamed, key=lambda x: x["length_m"], reverse=True)[: (20 - len(selected))]

        for rw in selected:
            # Count real OSM buildings & trees/greens within 100 m buffer of segment centroid
            bldg_cnt = sum(1 for (blat, blon) in building_centers if haversine_m(rw["lat"], rw["lon"], blat, blon) <= 100.0)
            green_cnt = sum(1 for (glat, glon) in (tree_pts + green_centers) if haversine_m(rw["lat"], rw["lon"], glat, glon) <= 100.0)
            dist_transit = min(haversine_m(rw["lat"], rw["lon"], tlat, tlon) for (tlat, tlon) in transit_pts)
            dist_hub = haversine_m(rw["lat"], rw["lon"], hub["lat"], hub["lon"])

            # Map real OSM highway class to Nayla's 3 typologies (A/B/C)
            hw = rw["highway"]
            if hw in ("primary", "trunk"):
                tipe = "Tipe C"
            elif hw in ("secondary", "tertiary"):
                tipe = "Tipe B"
            else:
                tipe = "Tipe A"

            # Normalize length into modular 100m units (capped at 100m-300m pilot segment unit for fair MILP)
            unit_100m = max(1, min(3, int(round(rw["length_m"] / 100.0))))
            all_corridors.append({
                "seg_id": f"{hub['id']}-{rw['osm_id']}",
                "osm_way_id": int(rw["osm_id"]),
                "hub_id": hub["id"],
                "hub_name": hub["name"],
                "city": hub["city"],
                "street_name": rw["name"],
                "highway_class": hw,
                "tipologi": tipe,
                "osm_length_m": round(rw["length_m"], 1),
                "modular_length_m": int(unit_100m * 100),
                "units_100m": unit_100m,
                "lat": round(rw["lat"], 6),
                "lon": round(rw["lon"], 6),
                "ew_orientation_factor": round(rw["ew_factor"], 3),
                "bldg_count_100m": int(bldg_cnt),
                "green_count_100m": int(green_cnt),
                "dist_transit_m": round(dist_transit, 1),
                "dist_hub_m": round(dist_hub, 1),
                "bpbd_zone_weight": hub["bpbd_zone"],
            })

        hub_stats[hub["id"]] = {
            "hub_name": hub["name"],
            "total_osm_ways_ge_65m": len(road_ways),
            "selected_corridors": len(selected),
            "osm_buildings_in_550m": len(building_centers),
            "osm_transit_nodes_in_550m": len(transit_pts),
            "osm_green_features_in_550m": len(tree_pts) + len(green_centers),
        }
        print(f"  {hub['id']}: ways={len(road_ways)}, selected={len(selected)}, bldgs={len(building_centers)}, transit={len(transit_pts)}, greens={len(tree_pts)+len(green_centers)}")
        time.sleep(0.8)

    df = pd.DataFrame(all_corridors)
    return df, hub_stats


def fetch_elevations(df):
    print("[3/4] Fetching real SRTM 30m ground elevations via Open-Meteo Elevation API...")
    lats = ",".join(str(x) for x in df["lat"].tolist())
    lons = ",".join(str(x) for x in df["lon"].tolist())
    r = requests.get("https://api.open-meteo.com/v1/elevation", params={"latitude": lats, "longitude": lons}, headers=HEADERS, timeout=25)
    r.raise_for_status()
    elevs = r.json()["elevation"]
    df["elevation_m"] = [round(float(e), 1) for e in elevs]
    print(f"  Elevation range across {len(df)} real corridors: {df['elevation_m'].min()} m to {df['elevation_m'].max()} m asl")
    return df


def norm01(series):
    mn, mx = float(series.min()), float(series.max())
    if mx - mn < 1e-9:
        return pd.Series(np.full(len(series), 0.5), index=series.index)
    return (series - mn) / (mx - mn)


def compute_engineering_and_milp(df, climate, hub_stats):
    print("[4/4] Computing hydrology, AHSP CAPEX/OPEX/TCO, MILP optimization & 3-weight sensitivity...")

    # Engineering calculations per corridor (100% deterministic formulas from Nada & Nayla)
    capex_list, opex_list, tco10_list, base_capex_list, base_tco10_list = [], [], [], [], []
    dq_list, vpori_full_list, vpori_eff_list, area_m2_list = [], [], [], []

    for _, row in df.iterrows():
        spec = TIPOLOGI[row["tipologi"]]
        u = row["units_100m"]
        area_m2 = u * 100.0 * spec["width_m"]
        area_ha = area_m2 / 10000.0
        # Rational method Q (L/s) = 0.00278 * C * I * A_ha * 1000
        q_konv = 0.00278 * BASELINE_BETON["c_konv"] * RAIN_INTENSITY_MM_H * area_ha * 1000.0
        q_tf = 0.00278 * spec["c_tf"] * RAIN_INTENSITY_MM_H * area_ha * 1000.0
        dq_ls = q_konv - q_tf
        v_full = area_m2 * SUBBASE_DEPTH_M * POROSITY_N
        v_eff = v_full * spec["bg_share"]

        capex = u * spec["capex_jt"]
        opex = u * spec["opex_jt"]
        tco10 = capex + 10.0 * opex
        b_capex = u * BASELINE_BETON["capex_jt"]
        b_tco10 = b_capex + 10.0 * (u * BASELINE_BETON["opex_jt"])

        area_m2_list.append(round(area_m2, 1))
        dq_list.append(round(dq_ls, 2))
        vpori_full_list.append(round(v_full, 2))
        vpori_eff_list.append(round(v_eff, 2))
        capex_list.append(round(capex, 1))
        opex_list.append(round(opex, 1))
        tco10_list.append(round(tco10, 1))
        base_capex_list.append(round(b_capex, 1))
        base_tco10_list.append(round(b_tco10, 1))

    df["area_m2"] = area_m2_list
    df["delta_q_ls"] = dq_list
    df["v_pori_full_m3"] = vpori_full_list
    df["v_pori_eff_m3"] = vpori_eff_list
    df["capex_jt"] = capex_list
    df["opex_yr_jt"] = opex_list
    df["tco_10yr_jt"] = tco10_list
    df["baseline_capex_jt"] = base_capex_list
    df["baseline_tco_10yr_jt"] = base_tco10_list

    # Real open-data spatial risk proxies (author-designed composite index, 0-1 normalized)
    # 1) Heat proxy: high building density + low green features + East-West canyon solar exposure
    bldg_n = norm01(df["bldg_count_100m"])
    green_def_n = 1.0 - norm01(df["green_count_100m"])
    ew_n = df["ew_orientation_factor"]
    df["heat_proxy_score"] = (0.45 * bldg_n + 0.35 * green_def_n + 0.20 * ew_n).round(4)

    # 2) Flood/Ponding proxy: low relative elevation (SRTM) + impervious building density + hub BPBD zone weight
    elev_low_n = 1.0 - norm01(df["elevation_m"])
    df["flood_proxy_score"] = (0.45 * elev_low_n + 0.30 * bldg_n + 0.25 * df["bpbd_zone_weight"]).round(4)

    # 3) Transit pedestrian access priority: closer to real OSM transit stop (<= 600 m TOD) + arterial/collector walk demand
    transit_prox_n = 1.0 - norm01(df["dist_transit_m"])
    hub_prox_n = 1.0 - norm01(df["dist_hub_m"])
    df["transit_access_score"] = (0.60 * transit_prox_n + 0.40 * hub_prox_n).round(4)

    # 3 Weighting Schemes for Sensitivity Analysis
    schemes = {
        "S1_Utama": {"label": "Skema 1: Rancangan Utama (0,35 Panas / 0,35 Genangan / 0,30 Transit)", "w": (0.35, 0.35, 0.30)},
        "S2_Merata": {"label": "Skema 2: Bobot Merata (0,33 / 0,33 / 0,34)", "w": (1 / 3, 1 / 3, 1 / 3)},
        "S3_Genangan": {"label": "Skema 3: Dominan Mitigasi Genangan (0,20 Panas / 0,60 Genangan / 0,20 Transit)", "w": (0.20, 0.60, 0.20)},
    }

    for sk, info in schemes.items():
        wh, wf, wt = info["w"]
        df[f"priority_{sk}"] = (wh * df["heat_proxy_score"] + wf * df["flood_proxy_score"] + wt * df["transit_access_score"]).round(4)

    # Main composite score (0-100 scale for readability)
    df["teduh_score_100"] = (df["priority_S1_Utama"] * 100.0).round(2)

    # Benefit per corridor for MILP: Priority Score * modular length (m) * hydrology multiplier
    # Objective: maximize sum_i (teduh_score_i * units_100m_i * delta_q_ls_i^0.5) subject to sum_i capex_i * x_i <= Budget
    def solve_milp_for_budget(score_col, budget_jt):
        benefit = (df[score_col].values * df["delta_q_ls"].values)
        cost = df["capex_jt"].values
        n = len(df)
        res = milp(
            c=-benefit,
            constraints=LinearConstraint(cost.reshape(1, -1), lb=0.0, ub=budget_jt),
            integrality=np.ones(n),
            bounds=Bounds(0, 1),
        )
        sel = np.round(res.x).astype(int)
        return sel

    def solve_baseline_protocol_only(budget_jt):
        # Conventional policy: revitalize widest/longest main arterial corridors first without dual heat-flood risk scoring
        order = df.sort_values(by=["units_100m", "capex_jt", "osm_length_m"], ascending=[False, False, False]).index.tolist()
        sel = np.zeros(len(df), dtype=int)
        spent = 0.0
        for idx in order:
            c = df.loc[idx, "capex_jt"]
            if spent + c <= budget_jt:
                sel[idx] = 1
                spent += c
        return sel

    def solve_baseline_transit_only(budget_jt):
        # Conventional TOD-only policy: pick corridors closest to transit stop ignoring heat & flood risk
        order = df.sort_values(by=["dist_transit_m", "dist_hub_m"], ascending=[True, True]).index.tolist()
        sel = np.zeros(len(df), dtype=int)
        spent = 0.0
        for idx in order:
            c = df.loc[idx, "capex_jt"]
            if spent + c <= budget_jt:
                sel[idx] = 1
                spent += c
        return sel

    def summarize_sel(sel, score_col="priority_S1_Utama"):
        sub = df[sel == 1]
        return {
            "n_corridors": int(len(sub)),
            "total_length_m": int(sub["modular_length_m"].sum()),
            "total_capex_jt": round(float(sub["capex_jt"].sum()), 1),
            "total_opex_yr_jt": round(float(sub["opex_yr_jt"].sum()), 1),
            "total_tco_10yr_jt": round(float(sub["tco_10yr_jt"].sum()), 1),
            "total_delta_q_ls": round(float(sub["delta_q_ls"].sum()), 2),
            "total_v_pori_eff_m3": round(float(sub["v_pori_eff_m3"].sum()), 1),
            "total_v_pori_full_m3": round(float(sub["v_pori_full_m3"].sum()), 1),
            "mean_risk_score_100": round(float(sub[score_col].mean() * 100.0), 2) if len(sub) else 0.0,
            "weighted_risk_impact": round(float((sub[score_col] * sub["delta_q_ls"]).sum()), 2),
            "type_counts": {t: int((sub["tipologi"] == t).sum()) for t in ["Tipe A", "Tipe B", "Tipe C"]},
            "hub_counts": {h["id"]: int((sub["hub_id"] == h["id"]).sum()) for h in HUBS},
        }

    budget_scenarios = {}
    for b_miliar in [5, 10, 15]:
        b_jt = b_miliar * 1000.0
        sel_milp = solve_milp_for_budget("priority_S1_Utama", b_jt)
        sel_proto = solve_baseline_protocol_only(b_jt)
        sel_tod = solve_baseline_transit_only(b_jt)
        m_sum = summarize_sel(sel_milp)
        p_sum = summarize_sel(sel_proto)
        t_sum = summarize_sel(sel_tod)
        budget_scenarios[f"Rp{b_miliar}M"] = {
            "budget_jt": b_jt,
            "teduh_flow_milp": m_sum,
            "baseline_protokol": p_sum,
            "baseline_transit_only": t_sum,
            "gain_vs_protokol_impact_pct": round((m_sum["weighted_risk_impact"] - p_sum["weighted_risk_impact"]) / max(p_sum["weighted_risk_impact"], 1e-6) * 100.0, 1),
            "gain_vs_protokol_dq_pct": round((m_sum["total_delta_q_ls"] - p_sum["total_delta_q_ls"]) / max(p_sum["total_delta_q_ls"], 1e-6) * 100.0, 1),
            "gain_vs_transit_impact_pct": round((m_sum["weighted_risk_impact"] - t_sum["weighted_risk_impact"]) / max(t_sum["weighted_risk_impact"], 1e-6) * 100.0, 1),
        }
        if b_miliar == 10:
            df["selected_Rp10M_MILP"] = sel_milp

    # Sensitivity Analysis across the 3 weighting schemes at Pilot Budget Rp 10 Miliar
    sens = {}
    base_rank = df["priority_S1_Utama"]
    base_sel_10m = set(df.loc[solve_milp_for_budget("priority_S1_Utama", 10000.0) == 1, "seg_id"])
    base_top15 = set(df.nlargest(15, "priority_S1_Utama")["seg_id"])

    for sk, info in schemes.items():
        rho, pval = spearmanr(base_rank, df[f"priority_{sk}"])
        sel_k = solve_milp_for_budget(f"priority_{sk}", 10000.0)
        sel_ids = set(df.loc[sel_k == 1, "seg_id"])
        top15_k = set(df.nlargest(15, f"priority_{sk}")["seg_id"])
        jaccard_milp = len(base_sel_10m & sel_ids) / max(len(base_sel_10m | sel_ids), 1) * 100.0
        overlap_top15 = len(base_top15 & top15_k) / 15.0 * 100.0
        sens[sk] = {
            "label": info["label"],
            "spearman_rho_vs_S1": round(float(rho), 4),
            "spearman_p_value": float(pval),
            "top15_overlap_pct": round(float(overlap_top15), 1),
            "milp_10m_jaccard_pct": round(float(jaccard_milp), 1),
            "milp_10m_summary": summarize_sel(sel_k, f"priority_{sk}"),
        }

    # Save Single Source of Truth files
    csv_path = f"{BASE_DIR}\\data\\corridors_jakarta_real.csv"
    df_sorted = df.sort_values(by="teduh_score_100", ascending=False).reset_index(drop=True)
    df_sorted.to_csv(csv_path, index=False, encoding="utf-8")

    summary = {
        "meta": {
            "project": "TEDUH-FLOW (IYIEC 2027)",
            "total_corridors_analyzed": int(len(df)),
            "total_network_length_m": int(df["modular_length_m"].sum()),
            "total_capex_all_corridors_jt": round(float(df["capex_jt"].sum()), 1),
            "hub_stats": hub_stats,
            "data_provenance": {
                "street_network_and_transit": "OpenStreetMap Overpass API (real ways, buildings, trees, transit nodes within 550 m radius of 3 Jakarta transit hubs)",
                "climate_and_rain": "NASA POWER Daily API 2021-2025 (1,826 days real meteorological series)",
                "elevation": "Open-Meteo SRTM 30m DEM API (real ground elevation per segment centroid)",
                "status_disclaimer": "Spatial estimate & pre-validation model; requires in-situ microclimate (UTCI/WBGT) and utility survey during 100 m pilot.",
            },
        },
        "climate_nasa_power": climate,
        "typology_specs": TIPOLOGI,
        "baseline_beton": BASELINE_BETON,
        "budget_scenarios": budget_scenarios,
        "sensitivity_3_schemes": sens,
        "top_10_corridors": df_sorted.head(10)[
            ["seg_id", "hub_name", "street_name", "tipologi", "modular_length_m", "elevation_m", "dist_transit_m", "bldg_count_100m", "green_count_100m", "teduh_score_100", "delta_q_ls", "v_pori_eff_m3", "capex_jt", "selected_Rp10M_MILP"]
        ].to_dict(orient="records"),
    }

    json_path = f"{BASE_DIR}\\data\\results_summary.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("\n=== SUMMARY OF REAL JAKARTA MILP OPTIMIZATION (Rp 10 MILIAR) ===")
    s10 = budget_scenarios["Rp10M"]
    print("TEDUH-FLOW MILP:", s10["teduh_flow_milp"])
    print("Baseline Protokol:", s10["baseline_protokol"])
    print("Gain Impact vs Protokol:", s10["gain_vs_protokol_impact_pct"], "% | Gain dQ:", s10["gain_vs_protokol_dq_pct"], "%")
    print("Sensitivity Spearman:", {k: v["spearman_rho_vs_S1"] for k, v in sens.items()})
    print(f"Saved {csv_path} & {json_path}")


if __name__ == "__main__":
    climate = fetch_nasa_power()
    df, hub_stats = process_osm_corridors()
    df = fetch_elevations(df)
    compute_engineering_and_milp(df, climate, hub_stats)
