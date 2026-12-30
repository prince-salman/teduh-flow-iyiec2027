import os
import sys
import subprocess
import fitz  # PyMuPDF

BASE_DIR = r"C:\Users\Salman\.gemini\antigravity\scratch\iyiec2027-teduh-flow"
DOCX_PATH = f"{BASE_DIR}\\output\\IYIEC_Infrastruktur_TEDUH-FLOW_Muhamad Salman_President University.docx"
PDF_PATH = f"{BASE_DIR}\\output\\IYIEC_Infrastruktur_TEDUH-FLOW_Muhamad Salman_President University.pdf"
PREVIEW_DIR = f"{BASE_DIR}\\output\\pdf_audit_pages"
os.makedirs(PREVIEW_DIR, exist_ok=True)


def convert_docx_to_pdf_word_com(docx_path, pdf_path):
    ps = f"""
    $word = New-Object -ComObject Word.Application
    $word.Visible = $false
    $word.DisplayAlerts = 0
    try {{
        $doc = $word.Documents.Open('{docx_path}', $false, $true)
        $doc.Fields.Update() | Out-Null
        $doc.SaveAs([ref]'{pdf_path}', [ref]17)
        $doc.Close($false)
    }} finally {{
        $word.Quit()
        [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
    }}
    """
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Word COM PDF conversion failed:\n{res.stderr}\n{res.stdout}")
    print(f"Converted DOCX -> PDF via Microsoft Word COM: {pdf_path}")


def audit_pdf(pdf_path):
    size_mb = os.path.getsize(pdf_path) / (1024 * 1024)
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    print(f"\n=== FORENSIC PDF AUDIT REPORT ===")
    print(f"File: {os.path.basename(pdf_path)}")
    print(f"Size: {size_mb:.2f} MB (Guidebook max: 25.00 MB) -> {'OK' if size_mb <= 25 else 'FAIL'}")
    print(f"Total pages (incl. Cover, Daftar Pustaka, Lampiran): {total_pages}")

    dp_page = None
    lamp_page = None
    all_text = []
    for i, page in enumerate(doc):
        rect = page.rect
        w_mm = rect.width * 25.4 / 72.0
        h_mm = rect.height * 25.4 / 72.0
        assert abs(w_mm - 210.0) < 2.0 and abs(h_mm - 297.0) < 2.0, f"Page {i+1} not A4: {w_mm:.1f}x{h_mm:.1f}mm"
        txt = page.get_text("text")
        all_text.append(txt)
        first_line = next((ln.strip() for ln in txt.splitlines() if ln.strip()), "")
        if "DAFTAR PUSTAKA" in txt and dp_page is None and i > 0:
            dp_page = i + 1
        if "LAMPIRAN" in txt and lamp_page is None and i > 0:
            lamp_page = i + 1
        print(f"  Page {i+1:02d} ({w_mm:.0f}x{h_mm:.0f}mm) | chars={len(txt):4d} | top: {first_line[:65]}")

        # Render PNG for visual 100% no-zoom inspection
        pix = page.get_pixmap(dpi=135)
        pix.save(f"{PREVIEW_DIR}\\page_{i+1:02d}.png")

    body_pages = (dp_page - 2) if dp_page else (total_pages - 1)
    print(f"\nBody pages (Pendahuluan s.d. Kesimpulan, excl. Cover & Daftar Pustaka): {body_pages} pages (Guidebook max: 15 pages) -> {'OK' if body_pages <= 15 else 'OVER LIMIT!'}")
    print(f"Daftar Pustaka starts on PDF page: {dp_page} | Lampiran starts on PDF page: {lamp_page}")

    joined = "\n".join(all_text)
    leaks = {
        "em_dash": joined.count("—"),
        "double_star": joined.count("**"),
        "single_star": joined.count("*"),
        "braces": joined.count("{{") + joined.count("}}"),
        "exclamation": joined.count("!"),
        "terbukti": joined.lower().count("terbukti"),
        "membuktikan": joined.lower().count("membuktikan"),
        "menjamin": joined.lower().count("menjamin"),
        "belum_pernah_ada": joined.lower().count("belum pernah ada"),
    }
    print("Leak & Overclaim Scan:", leaks)
    doc.close()


if __name__ == "__main__":
    convert_docx_to_pdf_word_com(DOCX_PATH, PDF_PATH)
    audit_pdf(PDF_PATH)
