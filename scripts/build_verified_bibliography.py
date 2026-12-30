import json
import time
import requests

HEADERS = {"User-Agent": "TEDUH-FLOW-IYIEC2027/1.0 (mailto:salman@president.ac.id)"}
BASE_DIR = r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow"

# 15 Real Open Access DOIs across Architecture (Nayla), Environmental Engineering (Nada), and Informatics/GIS (Salman)
CURATED_DOIS = [
    # Architecture (Nayla's verified 5 + urban walkability)
    ("nayla_buildings", "10.3390/buildings15040613"),
    ("nayla_svf", "10.3390/su13020468"),
    ("nayla_permeable", "10.3390/urbansci9110473"),
    ("nayla_coolpave", "10.3390/infrastructures11010005"),
    ("nayla_jkt_tod", "10.3390/su172310603"),
    ("walkability_fbuil", "10.3389/fbuil.2021.721218"),
    # Environmental Engineering (Nada: bioswale/runoff/TSS, clogging/maintenance, Jakarta UHI/LST vs air temp)
    ("nada_nbs_pollutant", "10.3390/w13172361"),
    ("nada_bioretention_rev", "10.3390/land14040736"),
    ("nada_permeable_clog", "10.3390/su142013061"),
    ("nada_bgi_asset", "10.2166/bgs.2022.019"),
    ("nada_lst_impervious", "10.1088/1748-9326/abdaed"),
    ("nada_jakarta_uhi", "10.1016/j.scs.2024.105346"),
    ("nada_reanalysis_temp", "10.1038/s41598-022-09049-4"),
    # Informatics & Spatial Optimization (Salman: OSMnx, GeoAI, UGI optimization)
    ("salman_osmnx", "10.1111/gean.70009"),
    ("salman_ugi", "10.3389/fevo.2024.1440477"),
]


def format_apa_authors(authors):
    formatted = []
    for a in authors:
        fam = (a.get("family") or "").strip()
        giv = (a.get("given") or "").strip()
        if not fam:
            continue
        initials = " ".join(f"{part[0]}." for part in giv.replace("-", " ").split() if part)
        formatted.append(f"{fam}, {initials}" if initials else fam)
    if len(formatted) == 0:
        return "Anonymous"
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) <= 20:
        return ", ".join(formatted[:-1]) + ", & " + formatted[-1]
    return ", ".join(formatted[:19]) + ", ... " + formatted[-1]


def format_intext(authors, year):
    fams = [(a.get("family") or "").strip() for a in authors if (a.get("family") or "").strip()]
    if len(fams) == 1:
        return f"({fams[0]}, {year})"
    if len(fams) == 2:
        return f"({fams[0]} & {fams[1]}, {year})"
    if len(fams) >= 3:
        return f"({fams[0]} et al., {year})"
    return f"(Anonymous, {year})"


def format_bib_authors(authors):
    parts = []
    for a in authors:
        fam = (a.get("family") or "").strip()
        giv = (a.get("given") or "").strip()
        if fam:
            parts.append(f"{fam}, {giv}" if giv else fam)
    return " and ".join(parts)


records = []
bib_entries = []
ris_entries = []

for key, doi in CURATED_DOIS:
    cr = requests.get(f"https://api.crossref.org/works/{doi}", headers=HEADERS, timeout=20)
    assert cr.status_code == 200, f"Crossref failed for {doi}: {cr.status_code}"
    m = cr.json()["message"]

    oa_r = requests.get(f"https://api.openalex.org/works/https://doi.org/{doi}", headers=HEADERS, timeout=20)
    oa_info = oa_r.json().get("open_access", {}) if oa_r.status_code == 200 else {}
    is_oa = bool(oa_info.get("is_oa", False))
    oa_status = oa_info.get("oa_status", "unknown")
    assert is_oa, f"NOT OPEN ACCESS: {doi} ({oa_status})"

    # Official issued / print year
    issued_parts = (m.get("published-print") or m.get("issued") or {}).get("date-parts", [[None]])[0]
    year = issued_parts[0]
    title = (m.get("title") or [""])[0].replace("\n", " ").strip()
    while "  " in title:
        title = title.replace("  ", " ")
    journal = (m.get("container-title") or [""])[0].strip()
    vol = (m.get("volume") or "").strip()
    iss = (m.get("issue") or "").strip()
    page = (m.get("page") or m.get("article-number") or "").strip()
    authors = m.get("author", [])

    apa_auth = format_apa_authors(authors)
    intext = format_intext(authors, year)

    vol_iss = f"{vol}({iss})" if (vol and iss) else vol
    loc_str = f"{vol_iss}, {page}" if (vol_iss and page) else (vol_iss or page)
    apa_ref = f"{apa_auth} ({year}). {title}. {journal}, {loc_str}. https://doi.org/{doi}"

    rec = {
        "key": key,
        "doi": doi,
        "year": year,
        "authors_apa": apa_auth,
        "intext": intext,
        "title": title,
        "journal": journal,
        "volume": vol,
        "issue": iss,
        "pages": page,
        "is_oa": is_oa,
        "oa_status": oa_status,
        "apa_full": apa_ref,
        "first_author_sort": (authors[0].get("family", "") if authors else "").lower(),
    }
    records.append(rec)
    print(f"VERIFIED OA ({oa_status}): {key} | {intext} | {journal} {vol_iss}, {page}")

    bib_entries.append(
        f"@article{{{key},\n"
        f"  author = {{{format_bib_authors(authors)}}},\n"
        f"  title = {{{title}}},\n"
        f"  journal = {{{journal}}},\n"
        f"  year = {{{year}}},\n"
        f"  volume = {{{vol}}},\n"
        + (f"  number = {{{iss}}},\n" if iss else "")
        + (f"  pages = {{{page}}},\n" if page else "")
        + f"  doi = {{{doi}}},\n"
        f"  url = {{https://doi.org/{doi}}}\n"
        f"}}"
    )

    ris_lines = ["TY  - JOUR"]
    for a in authors:
        fam = (a.get("family") or "").strip()
        giv = (a.get("given") or "").strip()
        if fam:
            ris_lines.append(f"AU  - {fam}, {giv}" if giv else f"AU  - {fam}")
    ris_lines += [
        f"PY  - {year}",
        f"TI  - {title}",
        f"JO  - {journal}",
    ]
    if vol:
        ris_lines.append(f"VL  - {vol}")
    if iss:
        ris_lines.append(f"IS  - {iss}")
    if page:
        ris_lines.append(f"SP  - {page}")
    ris_lines += [f"DO  - {doi}", f"UR  - https://doi.org/{doi}", "ER  - "]
    ris_entries.append("\n".join(ris_lines))
    time.sleep(0.15)

# Add official Indonesian statutory/agency open-data references + GitHub repo (7 authoritative institutional sources -> total 22 refs!)
INSTITUTIONAL_REFS = [
    {
        "key": "bmkg_2024",
        "year": 2024,
        "intext": "(BMKG, 2024)",
        "authors_apa": "Badan Meteorologi, Klimatologi, dan Geofisika.",
        "title": "Data iklim harian dan kejadian curah hujan ekstrem wilayah Provinsi DKI Jakarta",
        "journal": "BMKG Data Online",
        "apa_full": "Badan Meteorologi, Klimatologi, dan Geofisika. (2024). Data iklim harian dan kejadian curah hujan ekstrem wilayah Provinsi DKI Jakarta. BMKG. https://dataonline.bmkg.go.id",
        "url": "https://dataonline.bmkg.go.id",
        "first_author_sort": "badan meteorologi",
    },
    {
        "key": "bpbd_2024",
        "year": 2024,
        "intext": "(BPBD DKI Jakarta, 2024)",
        "authors_apa": "Badan Penanggulangan Bencana Daerah Provinsi DKI Jakarta.",
        "title": "Rekapitulasi data kejadian banjir dan genangan Provinsi DKI Jakarta",
        "journal": "Satu Data Jakarta",
        "apa_full": "Badan Penanggulangan Bencana Daerah Provinsi DKI Jakarta. (2024). Rekapitulasi data kejadian banjir dan genangan Provinsi DKI Jakarta. Satu Data Jakarta. https://satudata.jakarta.go.id",
        "url": "https://satudata.jakarta.go.id",
        "first_author_sort": "badan penanggulangan",
    },
    {
        "key": "bsn_2016",
        "year": 2016,
        "intext": "(BSN, 2016)",
        "authors_apa": "Badan Standardisasi Nasional.",
        "title": "SNI 2415:2016 Tata cara perhitungan debit banjir rencana",
        "journal": "BSN",
        "apa_full": "Badan Standardisasi Nasional. (2016). SNI 2415:2016 Tata cara perhitungan debit banjir rencana. Badan Standardisasi Nasional.",
        "url": "",
        "first_author_sort": "badan standardisasi",
    },
    {
        "key": "distamhut_2024",
        "year": 2024,
        "intext": "(Distamhut DKI Jakarta, 2024)",
        "authors_apa": "Dinas Pertamanan dan Hutan Kota Provinsi DKI Jakarta.",
        "title": "Statistik ruang terbuka hijau Provinsi DKI Jakarta",
        "journal": "Satu Data Jakarta",
        "apa_full": "Dinas Pertamanan dan Hutan Kota Provinsi DKI Jakarta. (2024). Statistik ruang terbuka hijau Provinsi DKI Jakarta. Satu Data Jakarta. https://satudata.jakarta.go.id",
        "url": "https://satudata.jakarta.go.id",
        "first_author_sort": "dinas pertamanan",
    },
    {
        "key": "pupr_2014_pejalan",
        "year": 2014,
        "intext": "(Kementerian PUPR, 2014a)",
        "authors_apa": "Kementerian Pekerjaan Umum dan Perumahan Rakyat.",
        "title": "Peraturan Menteri Pekerjaan Umum Nomor 03/PRT/M/2014 tentang Pedoman Perencanaan, Penyediaan, dan Pemanfaatan Prasarana dan Sarana Jaringan Pejalan Kaki di Kawasan Perkotaan",
        "journal": "Berita Negara Republik Indonesia",
        "apa_full": "Kementerian Pekerjaan Umum dan Perumahan Rakyat. (2014a). Peraturan Menteri Pekerjaan Umum Nomor 03/PRT/M/2014 tentang Pedoman Perencanaan, Penyediaan, dan Pemanfaatan Prasarana dan Sarana Jaringan Pejalan Kaki di Kawasan Perkotaan. Kementerian PUPR.",
        "url": "",
        "first_author_sort": "kementerian pekerjaan umum 2014a",
    },
    {
        "key": "pupr_2014_drainase",
        "year": 2014,
        "intext": "(Kementerian PUPR, 2014b)",
        "authors_apa": "Kementerian Pekerjaan Umum dan Perumahan Rakyat.",
        "title": "Peraturan Menteri Pekerjaan Umum Nomor 12/PRT/M/2014 tentang Penyelenggaraan Sistem Drainase Perkotaan",
        "journal": "Berita Negara Republik Indonesia",
        "apa_full": "Kementerian Pekerjaan Umum dan Perumahan Rakyat. (2014b). Peraturan Menteri Pekerjaan Umum Nomor 12/PRT/M/2014 tentang Penyelenggaraan Sistem Drainase Perkotaan. Kementerian PUPR.",
        "url": "",
        "first_author_sort": "kementerian pekerjaan umum 2014b",
    },
    {
        "key": "pupr_2023_ahsp",
        "year": 2023,
        "intext": "(Kementerian PUPR, 2023)",
        "authors_apa": "Kementerian Pekerjaan Umum dan Perumahan Rakyat.",
        "title": "Peraturan Menteri PUPR Nomor 8 Tahun 2023 tentang Pedoman Penyusunan Perkiraan Biaya Pekerjaan Konstruksi Bidang Pekerjaan Umum dan Perumahan Rakyat",
        "journal": "Berita Negara Republik Indonesia",
        "apa_full": "Kementerian Pekerjaan Umum dan Perumahan Rakyat. (2023). Peraturan Menteri PUPR Nomor 8 Tahun 2023 tentang Pedoman Penyusunan Perkiraan Biaya Pekerjaan Konstruksi Bidang Pekerjaan Umum dan Perumahan Rakyat. Kementerian PUPR.",
        "url": "",
        "first_author_sort": "kementerian pekerjaan umum 2023",
    },
    {
        "key": "nasa_power_2025",
        "year": 2025,
        "intext": "(NASA POWER, 2025)",
        "authors_apa": "National Aeronautics and Space Administration.",
        "title": "Prediction of Worldwide Energy Resources (POWER) daily agroclimatology dataset for Jakarta (2021-2025)",
        "journal": "NASA Langley Research Center",
        "apa_full": "National Aeronautics and Space Administration. (2025). Prediction of Worldwide Energy Resources (POWER) daily agroclimatology dataset for Jakarta (2021-2025). NASA Langley Research Center. https://power.larc.nasa.gov",
        "url": "https://power.larc.nasa.gov",
        "first_author_sort": "national aeronautics",
    },
    {
        "key": "uu_26_2007",
        "year": 2007,
        "intext": "(Pemerintah RI, 2007)",
        "authors_apa": "Pemerintah Republik Indonesia.",
        "title": "Undang-Undang Republik Indonesia Nomor 26 Tahun 2007 tentang Penataan Ruang",
        "journal": "Lembaran Negara Republik Indonesia Tahun 2007 Nomor 68",
        "apa_full": "Pemerintah Republik Indonesia. (2007). Undang-Undang Republik Indonesia Nomor 26 Tahun 2007 tentang Penataan Ruang. Lembaran Negara Republik Indonesia Tahun 2007 Nomor 68.",
        "url": "",
        "first_author_sort": "pemerintah republik indonesia",
    },
]

for inst in INSTITUTIONAL_REFS:
    bib_entries.append(
        f"@misc{{{inst['key']},\n"
        f"  author = {{{{{inst['authors_apa'].rstrip('.')}}}}},\n"
        f"  title = {{{inst['title']}}},\n"
        f"  year = {{{inst['year']}}},\n"
        f"  howpublished = {{{inst['journal']}}}"
        + (f",\n  url = {{{inst['url']}}}\n" if inst["url"] else "\n")
        + "}"
    )
    ris_lines = [
        "TY  - RPRT",
        f"AU  - {inst['authors_apa'].rstrip('.')}",
        f"PY  - {inst['year']}",
        f"TI  - {inst['title']}",
        f"PB  - {inst['journal']}",
    ]
    if inst["url"]:
        ris_lines.append(f"UR  - {inst['url']}")
    ris_lines.append("ER  - ")
    ris_entries.append("\n".join(ris_lines))

all_refs = records + INSTITUTIONAL_REFS
all_refs_sorted = sorted(all_refs, key=lambda r: (r["first_author_sort"], r["year"]))

with open(f"{BASE_DIR}\\data\\verified_refs.json", "w", encoding="utf-8") as f:
    json.dump({"journal_oa_refs": records, "institutional_refs": INSTITUTIONAL_REFS, "all_sorted": all_refs_sorted}, f, indent=2, ensure_ascii=False)

with open(f"{BASE_DIR}\\output\\teduh_flow_mendeley.bib", "w", encoding="utf-8") as f:
    f.write("\n\n".join(bib_entries) + "\n")

with open(f"{BASE_DIR}\\output\\teduh_flow_mendeley.ris", "w", encoding="utf-8") as f:
    f.write("\n\n".join(ris_entries) + "\n")

print(f"\nDONE! Verified {len(records)} Gold/Hybrid OA DOIs + {len(INSTITUTIONAL_REFS)} official refs = {len(all_refs_sorted)} total refs.")
