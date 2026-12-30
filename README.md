# TEDUH-FLOW (IYIEC 2027 — President University)

**Judul Esai:** *TEDUH-FLOW: Optimasi Spasial Koridor Pejalan Kaki Biru-Hijau Berbasis Data Terbuka untuk Mendukung Mitigasi Panas dan Genangan Zona Transit Jakarta*

**Tim President University (Subtema 06: Infrastruktur, Transportasi, dan Perkotaan):**
1. **Muhamad Salman** (`001202600008`) — Informatics (Ketua Tim)
2. **Nayla Harisky Puteri** (`024202600005`) — Architecture
3. **Nada Ramadhani Althafunnisa** (`018202600027`) — Environmental Engineering

## Reproducibility & Single Source of Truth
Seluruh angka analisis spasial, hidrologi, ekonomi TCO, dan uji sensitivitas 3 skema bobot pada naskah berasal langsung dari data publik terbuka nyata (tanpa data sintetis):
- **Jaringan Jalan, Bangunan, Fitur Hijau & Halte Transit:** OpenStreetMap Overpass API (radius 550 m pada 3 simpul transit Jakarta: Stasiun Tanah Abang, Stasiun Manggarai, Simpul Kampung Melayu–Cawang; total 60 koridor nyata).
- **Iklim & Curah Hujan Harian (2021–2025, 1.826 hari):** NASA POWER Daily API.
- **Elevasi Permukaan (30 m):** Open-Meteo SRTM Elevation API.

## Struktur Repositori
- `scripts/fetch_real_data_and_optimize.py`: Akuisisi data publik nyata, perhitungan hidrologi Metode Rasional, AHSP CAPEX/OPEX/TCO, optimasi Knapsack-MILP (`scipy.optimize.milp`), dan uji sensitivitas 3 skema bobot.
- `scripts/build_verified_bibliography.py`: Verifikasi langsung DOI ke API Crossref & OpenAlex (100% Open Access) serta ekspor `teduh_flow_mendeley.bib` dan `teduh_flow_mendeley.ris`.
- `scripts/generate_figures.py`: Generasi diagram monokrom dan grafik ilmiah 300 DPI.
- `data/corridors_jakarta_real.csv` & `data/results_summary.json`: Dataset koridor nyata & Single Source of Truth JSON.
- `web/`: Aplikasi web produk nyata *real-time* (React + Vite + Tailwind CSS, Upload CSV/JSON, Full CRUD, Optimasi Anggaran, Ekspor CSV/JSON).
