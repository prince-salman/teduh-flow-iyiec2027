import json
import time
import requests

HEADERS = {"User-Agent": "TEDUH-FLOW-IYIEC2027/1.0 (mailto:salman@president.ac.id)"}

nayla_dois = [
    "10.3390/buildings15040613",
    "10.3390/su13020468",
    "10.3390/urbansci9110473",
    "10.3390/infrastructures11010005",
    "10.3390/su172310603",
    "10.3390/urbansci10010019",
]

print("=== 1. VERIFYING NAYLA'S 6 DOIs VIA CROSSREF + OPENALEX ===")
verified = []
for d in nayla_dois:
    r = requests.get(f"https://api.crossref.org/works/{d}", headers=HEADERS, timeout=20)
    if r.status_code == 200:
        m = r.json()["message"]
        title = (m.get("title") or [""])[0]
        issued = (m.get("issued", {}).get("date-parts") or [[None]])[0][0]
        journal = (m.get("container-title") or [""])[0]
        vol = m.get("volume", "")
        iss = m.get("issue", "")
        page = m.get("page") or m.get("article-number") or ""
        auths = [f"{a.get('family','')}, {a.get('given','')}" for a in m.get("author", [])]
        print(f"OK | {d} | {issued} | {journal} {vol}({iss}), {page} | {len(auths)} authors | {title[:80]}")
        verified.append({"doi": d, "year": issued, "journal": journal, "volume": vol, "issue": iss, "page": page, "authors": auths, "title": title})
    else:
        print(f"FAIL {r.status_code} | {d}")
    time.sleep(0.2)

print("\n=== 2. SEARCHING OPENALEX GOLD OPEN ACCESS (2021-2026) ===")
queries = [
    ("bioswale_runoff_tss", "bioswale bioretention permeable pavement runoff reduction TSS heavy metals"),
    ("permeable_clogging_maintenance", "permeable pavement clogging infiltration vacuum sweeping maintenance"),
    ("jakarta_uhi_lst_landsat", "Jakarta Urban Heat Island Land Surface Temperature Landsat NDVI"),
    ("lst_air_temp_utci", "Land Surface Temperature air temperature urban thermal comfort UTCI correlation"),
    ("osmnx_street_network", "OSMnx street network urban walkability pedestrian"),
    ("milp_green_infrastructure", "spatial optimization green infrastructure low impact development stormwater budget"),
]

oa_candidates = {}
for key, q in queries:
    url = "https://api.openalex.org/works"
    params = {
        "search": q,
        "filter": "open_access.is_oa:true,publication_year:2021-2026,type:article",
        "sort": "cited_by_count:desc",
        "per-page": 6,
    }
    resp = requests.get(url, params=params, headers=HEADERS, timeout=25)
    print(f"\n--- Query: {key} (HTTP {resp.status_code}) ---")
    items = []
    if resp.status_code == 200:
        for w in resp.json().get("results", []):
            doi_url = w.get("doi") or ""
            doi = doi_url.replace("https://doi.org/", "")
            yr = w.get("publication_year")
            title = w.get("title") or ""
            cited = w.get("cited_by_count", 0)
            oa_status = (w.get("open_access") or {}).get("oa_status", "")
            src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name", "")
            if doi and oa_status in ("gold", "diamond", "green", "hybrid"):
                print(f"  [{yr}] ({oa_status}, cites={cited}) {doi} | {src} | {title[:75]}")
                items.append({"doi": doi, "year": yr, "oa_status": oa_status, "cited": cited, "journal": src, "title": title})
    oa_candidates[key] = items
    time.sleep(0.25)

with open(r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow\data\ref_audit_raw.json", "w", encoding="utf-8") as f:
    json.dump({"nayla_verified": verified, "oa_candidates": oa_candidates}, f, indent=2, ensure_ascii=False)
print("\nSaved ref_audit_raw.json successfully.")
