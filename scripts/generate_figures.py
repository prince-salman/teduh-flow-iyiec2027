import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

BASE_DIR = r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow"
with open(f"{BASE_DIR}\\data\\results_summary.json", "r", encoding="utf-8") as f:
    RES = json.load(f)
DF = pd.read_csv(f"{BASE_DIR}\\data\\corridors_jakarta_real.csv")

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Arial", "DejaVu Sans"]
plt.rcParams["axes.edgecolor"] = "#222222"
plt.rcParams["axes.linewidth"] = 0.9


def draw_fig1_architecture():
    """Gambar 1: Monochrome 2x2 vertical-flow academic architecture diagram (6.0 x 5.2 in, zero text overflow)."""
    fig, ax = plt.subplots(figsize=(6.0, 5.1), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    def box(x, y, w, h, header, lines):
        ax.add_patch(patches.Rectangle((x, y), w, h, facecolor="#FFFFFF", edgecolor="#111111", linewidth=1.2))
        hh = 8.4
        ax.add_patch(patches.Rectangle((x, y + h - hh), w, hh, facecolor="#EFEFEF", edgecolor="#111111", linewidth=1.0))
        ax.text(x + w / 2, y + h - hh / 2, header, ha="center", va="center", fontsize=9.3, fontweight="bold", color="#111111")
        body_y = y + h - hh - 3.6
        for i, ln in enumerate(lines):
            ax.text(x + 2.0, body_y - i * 5.7, ln, ha="left", va="top", fontsize=8.4, color="#111111")

    # Top row: Stage 1 (Left) -> Stage 2 (Right)
    box(1.5, 57, 45.5, 39, "1. INPUT DATA PUBLIK TERBUKA", [
        "- Jaringan jalan & halte (OSM, 3 simpul)",
        "- Elevasi 30 m SRTM (Open-Meteo)",
        "- Hujan & iklim 2021-2025 (NASA POWER)",
        "- Data genangan & RTH (BPBD/Distamhut)",
        "- Proksi panas & kedap air (Landsat/OSM)",
    ])
    box(53.0, 57, 45.5, 39, "2. OPTIMASI SPASIAL MILP", [
        "- Indeks Risiko (Panas, Genangan, Transit)",
        "- Model Knapsack-MILP (Pagu APBD tetap)",
        "- Sensitivitas 3 skema bobot (rho > 0,94)",
        "- Pembanding: Baseline Protokol & TOD",
        "- Keluaran: Daftar ruas & tipologi optimal",
    ])

    # Bottom row: Stage 3 (Right) -> Stage 4 (Left)
    box(53.0, 8, 45.5, 39, "3. MODUL BIRU-HIJAU (A / B / C)", [
        "- Tipe A (1,8 m): PICP + rambatan tipis",
        "- Tipe B (2,8 m): PICP + bioswale 1,0 m",
        "- Tipe C (4,0 m): Plaza + rain garden",
        "- Hidrologi: C = 0,90 ke 0,35 + underdrain",
        "- Kepatuhan: Permen PUPR 03/2014",
    ])
    box(1.5, 8, 45.5, 39, "4. PILOT 100 m & TATA KELOLA", [
        "- Uji lapang: sensor mikroklimat UTCI",
        "- Uji infiltrasi & kalibrasi debit nyata",
        "- SOP perawatan anti-clogging (2x/thn)",
        "- Dana: APBD Bina Marga & KLB TOD",
        "- Gerbang Stop/Go sebelum skala kota",
    ])

    arrow_kw = dict(arrowstyle="-|>,head_length=0.6,head_width=0.36", color="#111111", lw=1.4)
    ax.annotate("", xy=(53.0, 76.5), xytext=(47.0, 76.5), arrowprops=arrow_kw)
    ax.annotate("", xy=(75.7, 47.0), xytext=(75.7, 57.0), arrowprops=arrow_kw)
    ax.text(77.2, 52.0, "Prioritas ruas", fontsize=8.6, va="center", color="#222222")
    ax.annotate("", xy=(47.0, 27.5), xytext=(53.0, 27.5), arrowprops=arrow_kw)
    ax.annotate("", xy=(24.2, 57.0), xytext=(24.2, 47.0), arrowprops=dict(arrowstyle="-|>,head_length=0.6,head_width=0.36", color="#333333", lw=1.2, ls="--"))
    ax.text(25.7, 52.0, "Umpan balik kalibrasi", fontsize=8.6, va="center", color="#222222")

    ax.text(50, 2.2, "Status: Arsitektur Sistem Pravalidasi (Pre-Validation Design) TEDUH-FLOW", ha="center", va="center", fontsize=8.5, style="italic", color="#333333")

    plt.tight_layout(pad=0.2)
    out = f"{BASE_DIR}\\figures\\fig1_architecture.png"
    fig.savefig(out, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print("Saved:", out)


def draw_fig2_cross_section():
    """Gambar 2: Clean CAD-style monochrome cross-section of Tipe B (2.8 m) at 6.0 x 4.4 in, zero overflow."""
    fig, ax = plt.subplots(figsize=(6.0, 4.4), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 74)
    ax.axis("off")

    # Subgrade compacted soil
    ax.add_patch(patches.Rectangle((8, 12), 88, 14, facecolor="#F4F4F4", edgecolor="#222222", lw=0.9))
    ax.text(46, 18.8, "Tanah Dasar Terpadatkan (Ksat < 5 mm/jam: Detention-First)", ha="center", va="center", fontsize=8.6, color="#222222")

    # Sub-base open-graded aggregate (30 cm, n=35%)
    ax.add_patch(patches.Rectangle((10, 26), 72, 11, facecolor="#E6E6E6", edgecolor="#111111", lw=1.1, hatch="..."))
    ax.text(33, 31.5, "Sub-base Agregat Pori\n(30 cm, n = 35%)", ha="center", va="center", fontsize=8.6, fontweight="bold",
            bbox=dict(boxstyle="square,pad=0.2", facecolor="#FFFFFF", edgecolor="#CCCCCC", lw=0.5))

    # Geotextile separator line
    ax.plot([10, 82], [26, 26], color="#111111", lw=2.0, ls="--")

    # Pedestrian PICP surface (x=10..56, 2% slope toward bioswale)
    picp_poly = patches.Polygon([(10, 43.8), (56, 42.6), (56, 37.0), (10, 37.0)], closed=True, facecolor="#FFFFFF", edgecolor="#111111", lw=1.2, hatch="|||")
    ax.add_patch(picp_poly)
    ax.add_patch(patches.Rectangle((28, 43.1), 6, 1.0, facecolor="#333333", edgecolor="#111111", lw=0.8))

    # Bioswale media filter (x=56..82)
    bio_poly = patches.Polygon([(56, 42.0), (60, 39.8), (78, 39.8), (82, 42.0), (82, 30.0), (56, 30.0)], closed=True, facecolor="#EFEFEF", edgecolor="#111111", lw=1.2)
    ax.add_patch(bio_poly)
    ax.text(69, 35.0, "Media Bioretensi\n(35-50 cm)", ha="center", va="center", fontsize=8.5, color="#111111")

    # Tree & local shrubs
    ax.plot([69, 69], [39.8, 53.5], color="#111111", lw=2.0)
    canopy = patches.Ellipse((69, 57.5), 18, 10, facecolor="#F5F5F5", edgecolor="#111111", lw=1.1)
    ax.add_patch(canopy)
    ax.text(69, 57.5, "Pohon Tanjung\n(Peneduh)", ha="center", va="center", fontsize=8.5, color="#111111")
    for sx in [61, 76]:
        ax.plot([sx, sx - 1.5], [39.8, 43.8], color="#222222", lw=1.0)
        ax.plot([sx, sx], [39.8, 44.5], color="#222222", lw=1.0)
        ax.plot([sx, sx + 1.5], [39.8, 43.8], color="#222222", lw=1.0)

    # Roadway asphalt & Box Culvert
    ax.add_patch(patches.Rectangle((82, 37), 14, 5.2, facecolor="#D8D8D8", edgecolor="#111111", lw=1.1))
    ax.text(89, 39.6, "Jalan\nAspal", ha="center", va="center", fontsize=8.5, color="#111111")
    ax.add_patch(patches.Rectangle((84.5, 16), 10.5, 13, facecolor="#FFFFFF", edgecolor="#111111", lw=1.4))
    ax.text(89.8, 22.5, "Saluran\nKota\n(Box\nCulvert)", ha="center", va="center", fontsize=8.2, color="#111111")

    # Perforated Underdrain & Overflow PVC pipe
    ax.add_patch(patches.Circle((76, 28.5), 1.8, facecolor="#FFFFFF", edgecolor="#111111", lw=1.3))
    ax.annotate("", xy=(84.5, 26.5), xytext=(77.8, 28.5), arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.3", color="#111111", lw=1.3))

    # Runoff flow arrow
    ax.annotate("", xy=(58, 43.6), xytext=(41, 44.9), arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.3", color="#111111", lw=1.2))
    ax.text(49.5, 46.5, "Kemiringan 2%", ha="center", va="bottom", fontsize=8.6, color="#111111")

    # Dimension lines
    ax.annotate("", xy=(82, 69), xytext=(10, 69), arrowprops=dict(arrowstyle="<->", color="#111111", lw=1.1))
    ax.text(46, 70.2, "Lebar Total Modul Tipe B = 2,80 m (Desain Pravalidasi)", ha="center", va="bottom", fontsize=9.4, fontweight="bold", color="#111111")
    ax.annotate("", xy=(56, 64.5), xytext=(10, 64.5), arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.0))
    ax.text(33, 65.5, "Lajur Bebas PICP: 1,80 m (>= 1,5 m PUPR)", ha="center", va="bottom", fontsize=8.6, color="#111111")
    ax.annotate("", xy=(82, 64.5), xytext=(56, 64.5), arrowprops=dict(arrowstyle="<->", color="#333333", lw=1.0))
    ax.text(69, 65.5, "Bioswale: 1,00 m", ha="center", va="bottom", fontsize=8.6, color="#111111")

    # Callout annotations
    ax.annotate("Ubin Pemandu (0,30 m)\n& PICP Albedo 0,40-0,50", xy=(31, 44.2), xytext=(10, 54.5),
                fontsize=8.6, color="#111111", arrowprops=dict(arrowstyle="->", color="#222222", lw=0.9))
    ax.annotate("Geotekstil Separator", xy=(22, 26.0), xytext=(10, 5.5),
                fontsize=8.6, color="#111111", arrowprops=dict(arrowstyle="->", color="#222222", lw=0.9))
    ax.annotate("Pipa Underdrain / Overflow\nPVC Ø150 mm ke Saluran Kota", xy=(78, 27.8), xytext=(46, 4.0),
                fontsize=8.6, color="#111111", arrowprops=dict(arrowstyle="->", color="#222222", lw=0.9))

    plt.tight_layout(pad=0.2)
    out = f"{BASE_DIR}\\figures\\fig2_cross_section.png"
    fig.savefig(out, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print("Saved:", out)


def draw_fig3_milp_results():
    """Gambar 3: Real Jakarta MILP Optimization & Sensitivity results (6.0 x 3.6 in, font >= 9.5 pt, monochrome/neutral)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.0, 3.55), dpi=300)

    # Panel A: Weighted Risk-Hydrology Impact across 3 Budgets
    budgets = ["Rp 5 M", "Rp 10 M", "Rp 15 M"]
    keys = ["Rp5M", "Rp10M", "Rp15M"]
    milp_v = [RES["budget_scenarios"][k]["teduh_flow_milp"]["weighted_risk_impact"] for k in keys]
    tod_v = [RES["budget_scenarios"][k]["baseline_transit_only"]["weighted_risk_impact"] for k in keys]
    proto_v = [RES["budget_scenarios"][k]["baseline_protokol"]["weighted_risk_impact"] for k in keys]

    x = np.arange(len(budgets))
    w = 0.25
    b1 = ax1.bar(x - w, milp_v, width=w, color="#1F2937", edgecolor="#111111", lw=0.8, label="TEDUH-FLOW MILP")
    b2 = ax1.bar(x, tod_v, width=w, color="#9CA3AF", edgecolor="#111111", lw=0.8, label="Baseline Transit")
    b3 = ax1.bar(x + w, proto_v, width=w, color="#FFFFFF", edgecolor="#111111", lw=0.8, hatch="///", label="Baseline Protokol")

    for bar in b1:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 2.0, f"{h:.1f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    for bar in b3:
        h = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, h + 2.0, f"{h:.1f}", ha="center", va="bottom", fontsize=8.2)

    ax1.set_xticks(x)
    ax1.set_xticklabels(budgets, fontsize=9.2)
    ax1.set_ylabel("Indeks Dampak Risiko-Hidrologi", fontsize=9.2)
    ax1.set_title("(a) Kinerja Alokasi Anggaran", fontsize=9.8, fontweight="bold", pad=6)
    ax1.set_ylim(0, 132)
    ax1.tick_params(axis="y", labelsize=8.8)
    ax1.grid(axis="y", linestyle=":", alpha=0.5, color="#666666")
    ax1.legend(fontsize=7.8, loc="upper left", frameon=True, facecolor="#FFFFFF", edgecolor="#CCCCCC")

    # Panel B: Real Elevation vs Priority Score of 60 Jakarta Corridors (Selected Rp 10M vs Non-Selected)
    sel = DF[DF["selected_Rp10M_MILP"] == 1]
    unsel = DF[DF["selected_Rp10M_MILP"] == 0]
    ax2.scatter(unsel["elevation_m"], unsel["teduh_score_100"], s=24, facecolors="#FFFFFF", edgecolors="#555555", lw=0.9, label="Kandidat Lain (n=53)")
    ax2.scatter(sel["elevation_m"], sel["teduh_score_100"], s=46, marker="s", color="#111111", label="Terpilih MILP Rp10M (n=7)")

    ax2.set_xlabel("Elevasi Tanah SRTM (m dpl)", fontsize=9.2)
    ax2.set_ylabel("Skor Prioritas TEDUH-FLOW", fontsize=9.2)
    ax2.set_title("(b) 60 Koridor Nyata Jakarta", fontsize=9.8, fontweight="bold", pad=6)
    ax2.set_ylim(18, 90)
    ax2.tick_params(labelsize=8.8)
    ax2.grid(True, linestyle=":", alpha=0.5, color="#666666")
    ax2.legend(fontsize=7.8, loc="lower left", frameon=True, facecolor="#FFFFFF", edgecolor="#CCCCCC")

    plt.tight_layout(pad=0.6)
    out = f"{BASE_DIR}\\figures\\fig3_milp_comparison.png"
    fig.savefig(out, dpi=300, facecolor="#FFFFFF")
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    draw_fig1_architecture()
    draw_fig2_cross_section()
    draw_fig3_milp_results()
