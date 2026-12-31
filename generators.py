"""Unified PDF & Excel document generators for SPJ & SPPD PB3."""

import io
import os
import re
import zipfile
import openpyxl
from openpyxl.styles import Alignment, Border, Font, Side
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_WORKSPACE = "/home/al_juan/Documents/Begadang PB3"
TEMPLATE_XLSX = os.path.join(ROOT_WORKSPACE, "kirim fito.xlsx")
LOCAL_LOGO_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "logo-klh.png")


def get_logo_bytes() -> bytes:
    if os.path.exists(LOCAL_LOGO_PNG):
        with open(LOCAL_LOGO_PNG, "rb") as f:
            return f.read()
    if os.path.exists(TEMPLATE_XLSX):
        with zipfile.ZipFile(TEMPLATE_XLSX) as z:
            return z.read("xl/media/image1.jpeg")
    buf = io.BytesIO()
    PILImage.new("RGB", (64, 64), (255, 255, 255)).save(buf, "JPEG")
    return buf.getvalue()


def safe_slug(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_")[:48]


def fmt_dot(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def fmt_comma(n: int) -> str:
    return f"{int(n):,}"


def terbilang(n: int) -> str:
    n = int(round(n))
    satuan = [
        "", "Satu", "Dua", "Tiga", "Empat", "Lima",
        "Enam", "Tujuh", "Delapan", "Sembilan", "Sepuluh", "Sebelas",
    ]
    if n < 12:
        return satuan[n]
    if n < 20:
        return terbilang(n - 10) + " Belas"
    if n < 100:
        return (terbilang(n // 10) + " Puluh " + terbilang(n % 10)).strip()
    if n < 200:
        return ("Seratus " + terbilang(n - 100)).strip()
    if n < 1000:
        return (terbilang(n // 100) + " Ratus " + terbilang(n % 100)).strip()
    if n < 2000:
        return ("Seribu " + terbilang(n - 1000)).strip()
    if n < 1000000:
        return (terbilang(n // 1000) + " Ribu " + terbilang(n % 1000)).strip()
    if n < 1000000000:
        return (terbilang(n // 1000000) + " Juta " + terbilang(n % 1000000)).strip()
    return str(n)


def calc_trip_per_person(trip: dict) -> dict:
    hari = int(trip.get("hari") or 1)
    tarif = int(trip.get("tarif") or 0)
    persen = int(trip.get("persen") or 60)
    transport = int(trip.get("transport_riil") or 0)
    uang_rapat = int(trip.get("uang_rapat") or 0)
    if trip.get("mode_tarif") == "rapat" and (uang_rapat > 0 or transport > 0):
        uh = uang_rapat
        total = uh + transport
    else:
        uh = int(round(hari * tarif * (persen / 100.0)))
        total = uh + transport
    return {"uh": uh, "transport": transport, "total": total}


def draw_underline_text(c, x, y, text, font_name, font_size, align="left"):
    c.setFont(font_name, font_size)
    w = c.stringWidth(text, font_name, font_size)
    tx = x - w / 2.0 if align == "center" else (x - w if align == "right" else x)
    c.drawString(tx, y, text)
    c.setLineWidth(0.5)
    c.line(tx, y - 1.5, tx + w, y - 1.5)


def wrap_text(c, text, font_name, font_size, max_width):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if c.stringWidth(test, font_name, font_size) <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# =========================================================
# 1. RINCIAN BIAYA PERJALANAN DINAS (PDF)
# =========================================================
def build_rincian_pdf(trip: dict, participants: list, settings: dict, out_path: str):
    page_w, page_h = A4
    logo_img = ImageReader(io.BytesIO(get_logo_bytes()))
    c = canvas.Canvas(out_path, pagesize=A4)
    c.setTitle(f"Rincian Biaya - {trip['no_st']}")

    margin_l = 18 * mm
    content_w = page_w - 36 * mm
    col_weights = [12.0, 56.0, 8.5, 8.5, 5.5, 5.5, 5.5, 23.0, 24.5, 13.0, 13.0, 25.0]
    total_w = sum(col_weights)
    col_x = [margin_l]
    for w in col_weights:
        col_x.append(col_x[-1] + w / total_w * content_w)

    calc = calc_trip_per_person(trip)
    jumlah = calc["total"]
    terb = terbilang(jumlah) + " Rupiah"
    is_rapat = trip.get("mode_tarif") == "rapat" and (calc["transport"] > 0 or int(trip.get("uang_rapat") or 0) > 0)

    for p in participants:
        nip_str = f"NIP. {p['nip']}" if p.get("nip") else "NIP."
        y_top = page_h - 18 * mm
        ag_center = (col_x[0] + col_x[7]) / 2.0
        logo_size = 18 * mm
        c.drawImage(logo_img, ag_center - logo_size / 2, y_top - logo_size, width=logo_size, height=logo_size, preserveAspectRatio=True, mask="auto")

        y = y_top - logo_size - 4 * mm
        c.setFont("Helvetica-Bold", 7.8)
        c.drawCentredString(ag_center, y, "KEMENTERIAN LINGKUNGAN HIDUP/")
        y -= 3.6 * mm
        c.drawCentredString(ag_center, y, "BADAN PENGENDALIAN LINGKUNGAN HIDUP")
        y -= 3.6 * mm
        c.drawCentredString(ag_center, y, "REPUBLIK INDONESIA")

        y -= 7.0 * mm
        c.setFont("Helvetica-Bold", 8.2)
        c.drawCentredString((col_x[0] + col_x[12]) / 2.0, y, "RINCIAN BIAYA PERJALANAN DINAS")

        y -= 5.2 * mm
        c.setFont("Helvetica", 7.8)
        c.drawString(col_x[0] + 1, y, "Lampiran SPPD")
        c.setFont("Helvetica-Bold", 7.8)
        c.drawString(col_x[3], y, f": {trip['no_st']}")

        y -= 4.2 * mm
        c.setFont("Helvetica", 7.8)
        c.drawString(col_x[0] + 1, y, "Tanggal")
        c.setFont("Helvetica-Bold", 7.8)
        c.drawString(col_x[3], y, f": {trip['tgl_st']}")

        y_tbl_top = y - 4.5 * mm
        y_hdr_bot = y_tbl_top - 5.5 * mm
        y_body_bot = y_hdr_bot - 46.0 * mm
        y_tot_bot = y_body_bot - 5.2 * mm
        y_terb_bot = y_tot_bot - 5.5 * mm

        c.setLineWidth(0.6)
        c.rect(col_x[0], y_tot_bot, col_x[12] - col_x[0], y_tbl_top - y_tot_bot)
        c.line(col_x[0], y_hdr_bot, col_x[12], y_hdr_bot)
        c.line(col_x[0], y_body_bot, col_x[12], y_body_bot)
        c.line(col_x[1], y_body_bot, col_x[1], y_tbl_top)
        c.line(col_x[8], y_tot_bot, col_x[8], y_tbl_top)
        c.line(col_x[9], y_tot_bot, col_x[9], y_tbl_top)
        c.rect(col_x[0], y_terb_bot, col_x[12] - col_x[0], 5.5 * mm)
        c.line(col_x[3], y_terb_bot, col_x[3], y_tot_bot)

        c.setFont("Helvetica-Bold", 7.8)
        yh = y_hdr_bot + 1.8 * mm
        c.drawCentredString((col_x[0] + col_x[1]) / 2.0, yh, "NO.")
        c.drawCentredString((col_x[1] + col_x[8]) / 2.0, yh, "PERINCIAN BIAYA")
        c.drawCentredString((col_x[8] + col_x[9]) / 2.0, yh, "JUMLAH")
        c.drawCentredString((col_x[9] + col_x[12]) / 2.0, yh, "KETERANGAN")

        c.setFont("Helvetica", 7.6)
        if is_rapat:
            rows = []
            if calc["uh"] > 0:
                hr_r = max(1, int(round(calc["uh"] / max(1, int(trip.get("tarif") or 130000)))))
                rows.append(("1", "Uang Rapat", str(hr_r), int(trip.get("tarif") or 130000), calc["uh"]))
            if calc["transport"] > 0:
                rows.append((str(len(rows) + 1), "Transportasi", "1", calc["transport"], calc["transport"]))
            for idx_r, (no_s, desc, hr_s, trf, sub) in enumerate(rows):
                yr = y_hdr_bot - (4.5 + idx_r * 4.6) * mm
                c.drawCentredString((col_x[0] + col_x[1]) / 2.0, yr, no_s)
                c.drawString(col_x[1] + 2, yr, desc)
                c.drawCentredString((col_x[2] + col_x[3]) / 2.0, yr, hr_s)
                c.drawCentredString((col_x[3] + col_x[4]) / 2.0, yr, "hr")
                c.drawCentredString((col_x[4] + col_x[5]) / 2.0, yr, "x")
                c.drawCentredString((col_x[5] + col_x[6]) / 2.0, yr, "1")
                c.drawCentredString((col_x[6] + col_x[7]) / 2.0, yr, "kl")
                c.drawString(col_x[7] + 2, yr, "Rp")
                c.drawRightString(col_x[8] - 2, yr, f"{fmt_dot(trf)} ,-")
                c.drawString(col_x[8] + 2, yr, "Rp")
                c.drawRightString(col_x[9] - 2, yr, f"{fmt_dot(sub)} ,-")
        else:
            yr = y_hdr_bot - 4.2 * mm
            c.drawCentredString((col_x[0] + col_x[1]) / 2.0, yr, "1")
            c.drawString(col_x[1] + 2, yr, trip.get("narasi_biaya") or f"Uang Harian Perjadin {trip['provinsi']}")
            c.drawCentredString((col_x[2] + col_x[3]) / 2.0, yr, str(trip["hari"]))
            c.drawCentredString((col_x[3] + col_x[4]) / 2.0, yr, "hr")
            c.drawCentredString((col_x[4] + col_x[5]) / 2.0, yr, "x")
            c.drawCentredString((col_x[5] + col_x[6]) / 2.0, yr, "1")
            c.drawCentredString((col_x[6] + col_x[7]) / 2.0, yr, "kl")
            c.drawString(col_x[7] + 2, yr, "Rp")
            c.drawRightString(col_x[8] - 2, yr, f"{fmt_dot(trip['tarif'])} ,-")
            c.drawString(col_x[8] + 2, yr, "Rp")
            c.drawRightString(col_x[9] - 2, yr, f"{fmt_dot(calc['uh'])} ,-")

        c.setFont("Helvetica-Bold", 7.8)
        yt = y_tot_bot + 1.6 * mm
        c.drawCentredString((col_x[0] + col_x[8]) / 2.0, yt, "JUMLAH")
        c.drawString(col_x[8] + 2, yt, "Rp")
        c.drawRightString(col_x[9] - 2, yt, f"{fmt_dot(jumlah)} ,-")

        ytb = y_terb_bot + 1.7 * mm
        c.drawString(col_x[0] + 2, ytb, "Terbilang :")
        c.setFont("Helvetica-BoldOblique", 7.2)
        c.drawString(col_x[3] + 3, ytb, terb)

        y_sig = y_terb_bot - 14.0 * mm
        c.setFont("Helvetica", 7.8)
        c.drawString(col_x[9], y_sig, "Jakarta,")
        y_sig -= 4.2 * mm
        c.drawString(col_x[1], y_sig, "Telah dibayar sejumlah")
        c.drawString(col_x[9], y_sig, "Telah menerima jumlah uang sebesar")

        y_box_bot = y_sig - 8.7 * mm
        c.setLineWidth(0.6)
        c.rect(col_x[1], y_box_bot, col_x[4] - col_x[1], 5.2 * mm)
        c.rect(col_x[9], y_box_bot, col_x[12] - col_x[9], 5.2 * mm)
        c.setFont("Helvetica-Bold", 7.8)
        c.drawString(col_x[1] + 2, y_box_bot + 1.6 * mm, "Rp")
        c.drawRightString(col_x[4] - 2, y_box_bot + 1.6 * mm, f"{fmt_dot(jumlah)} ,-")
        c.drawString(col_x[9] + 2, y_box_bot + 1.6 * mm, "Rp")
        c.drawRightString(col_x[12] - 2, y_box_bot + 1.6 * mm, f"{fmt_dot(jumlah)} ,-")

        y_role = y_box_bot - 5.5 * mm
        c.setFont("Helvetica", 7.8)
        c.drawString(col_x[1], y_role, "Bendahara Pengeluaran Pembantu,")
        c.drawString(col_x[9], y_role, "Yang Menerima,")

        y_name = y_role - 18.0 * mm
        draw_underline_text(c, col_x[1], y_name, settings["bendahara_nama"], "Helvetica", 7.8)
        draw_underline_text(c, col_x[9], y_name, p["nama"], "Helvetica", 7.6)

        y_nip = y_name - 3.8 * mm
        c.setFont("Helvetica", 7.6)
        c.drawString(col_x[1], y_nip, f"NIP. {settings['bendahara_nip']}")
        c.drawString(col_x[9], y_nip, nip_str)

        y_div = y_nip - 4.5 * mm
        c.setLineWidth(1.4)
        c.line(col_x[0], y_div, col_x[12], y_div)

        y_ram = y_div - 6.5 * mm
        c.setFont("Helvetica-Bold", 8.0)
        c.drawString(col_x[1], y_ram, "PERHITUNGAN SPPD RAMPUNG")
        for lbl, val in [("Ditetapkan sejumlah", fmt_dot(jumlah)), ("Yang telah dibayar semula", fmt_dot(jumlah)), ("Sisa kurang / lebih", "-")]:
            y_ram -= 5.0 * mm
            c.setFont("Helvetica", 7.8)
            c.drawString(col_x[1], y_ram, lbl)
            c.setFont("Helvetica-Bold", 7.8)
            c.drawRightString(col_x[8] - (6 if val == "-" else 2), y_ram, val)

        ppk_cx = (col_x[9] + col_x[12]) / 2.0
        y_ppk = y_ram - 3.5 * mm
        c.setFont("Helvetica", 7.8)
        c.drawCentredString(ppk_cx, y_ppk, "Pejabat Pembuat Komitmen")
        y_ppk_name = y_ppk - 18.0 * mm
        draw_underline_text(c, ppk_cx, y_ppk_name, settings["ppk_nama"], "Helvetica", 7.8, align="center")
        c.setFont("Helvetica", 7.6)
        c.drawCentredString(ppk_cx, y_ppk_name - 3.8 * mm, f"NIP. {settings['ppk_nip']}")
        c.showPage()

    c.save()
    return out_path


# =========================================================
# 2. SPPD HALAMAN DEPAN (PDF)
# =========================================================
def build_sppd_depan_pdf(trip: dict, participants: list, settings: dict, out_path: str):
    page_w, page_h = A4
    logo_img = ImageReader(io.BytesIO(get_logo_bytes()))
    c = canvas.Canvas(out_path, pagesize=A4)
    c.setTitle(f"SPPD Depan - {trip['no_st']}")

    for p in participants:
        x_left = 18 * mm
        x_right = page_w - 18 * mm
        y_top = page_h - 20 * mm
        y_bot = 38 * mm
        x_no = x_left + 11 * mm
        x_mid = x_left + 72 * mm
        x_p1 = x_left + 54 * mm
        x_p2 = x_left + 89 * mm

        c.setStrokeColorRGB(0, 0, 0)
        c.setFillColorRGB(0, 0, 0)
        c.setLineWidth(1.0)
        c.rect(x_left, y_bot, x_right - x_left, y_top - y_bot)

        hdr_center = x_left + 44 * mm
        logo_size = 16.5 * mm
        c.drawImage(logo_img, hdr_center - logo_size / 2, y_top - 4 * mm - logo_size, width=logo_size, height=logo_size, preserveAspectRatio=True, mask="auto")

        y = y_top - 24.5 * mm
        c.setFont("Helvetica-Bold", 7.8)
        c.drawCentredString(hdr_center, y, "KEMENTERIAN LINGKUNGAN HIDUP/")
        y -= 3.6 * mm
        c.drawCentredString(hdr_center, y, "BADAN PENGENDALIAN LINGKUNGAN HIDUP")
        y -= 3.6 * mm
        c.drawCentredString(hdr_center, y, "REPUBLIK INDONESIA")
        y -= 4.8 * mm
        c.setFont("Helvetica-Bold", 8.2)
        c.drawCentredString(hdr_center, y, "SURAT PERJALANAN DINAS (SPD)")

        y_tbl_top = y - 2.2 * mm
        c.setLineWidth(0.75)
        c.line(x_left, y_tbl_top, x_right, y_tbl_top)

        heights = [10.0, 10.5, 18.0, 16.5, 7.0, 12.5, 18.0, 6.5, 27.5, 16.5, 7.0]
        ys = [y_tbl_top]
        for h in heights:
            ys.append(ys[-1] - h * mm)
        y1, y2, y3, y4, y5, y6, y7, y8h, y8b, y9, y10 = ys[1:]

        c.setLineWidth(0.65)
        for yy in ys[1:]:
            c.line(x_left, yy, x_right, yy)
        c.line(x_no, y10, x_no, y_tbl_top)
        c.line(x_mid, y7, x_mid, y_tbl_top)
        c.line(x_mid, y10, x_mid, y8b)
        c.line(x_p1, y8b, x_p1, y7)
        c.line(x_p2, y8b, x_p2, y7)

        f_reg, f_sz, pad_l = "Helvetica", 8.0, 2.5 * mm
        c.setFont(f_reg, f_sz)

        # Row 1
        c.drawCentredString((x_left + x_no) / 2, y1 + 4.0 * mm, "1.")
        c.drawString(x_no + pad_l, y1 + 4.0 * mm, "Pejabat Pembuat Komitmen")
        ty = y_tbl_top - 4.5 * mm
        for ln in wrap_text(c, "Pejabat Pembuat Komitmen Direktorat Pengelolaan Bahan Berbahaya dan Beracun", f_reg, f_sz, x_right - x_mid - 4 * mm):
            c.drawString(x_mid + pad_l, ty, ln)
            ty -= 3.8 * mm

        # Row 2
        c.drawCentredString((x_left + x_no) / 2, y2 + 4.2 * mm, "2.")
        c.drawString(x_no + pad_l, y2 + 4.2 * mm, "Nama/NIP Pegawai yang melaksanakan")
        if p.get("nip"):
            c.drawString(x_mid + pad_l, y1 - 4.2 * mm, p["nama"])
            c.drawString(x_mid + pad_l, y1 - 8.2 * mm, f"NIP. {p['nip']}")
        else:
            c.drawString(x_mid + pad_l, y2 + 4.2 * mm, p["nama"])

        # Row 3
        c.drawCentredString((x_left + x_no) / 2, y2 - 5.0 * mm, "3.")
        c.drawString(x_no + pad_l, y2 - 5.0 * mm, "a. Pangkat dan Golongan")
        c.drawString(x_no + pad_l, y2 - 10.5 * mm, "b. Jabatan/Instansi")
        c.drawString(x_no + pad_l, y2 - 16.0 * mm, "c. Tingkat Biaya Perjalanan Dinas")
        c.drawString(x_mid + pad_l, y2 - 5.0 * mm, f"a.  {p.get('gol') or ''}".rstrip())
        c.drawString(x_mid + pad_l, y2 - 10.5 * mm, f"b.  {p.get('jabatan_sppd') or 'Staf Dit Pengelolaan B3'}")
        c.drawString(x_mid + pad_l, y2 - 16.0 * mm, "c.")

        # Row 4
        c.drawCentredString((x_left + x_no) / 2, y3 - 5.0 * mm, "4.")
        c.drawString(x_no + pad_l, y3 - 5.0 * mm, "Maksud perjalanan dinas")
        ty = y3 - 5.0 * mm
        for ln in wrap_text(c, trip["kegiatan"], f_reg, f_sz, x_right - x_mid - 4 * mm)[:3]:
            c.drawString(x_mid + pad_l, ty, ln)
            ty -= 4.0 * mm

        # Row 5
        c.drawCentredString((x_left + x_no) / 2, y5 + 2.3 * mm, "5.")
        c.drawString(x_no + pad_l, y5 + 2.3 * mm, "Alat angkut yang dipergunakan")
        c.drawString(x_mid + pad_l, y5 + 2.3 * mm, "Kendaraan Umum")

        # Row 6
        c.drawCentredString((x_left + x_no) / 2, y5 - 4.8 * mm, "6.")
        c.drawString(x_no + pad_l, y5 - 4.8 * mm, "a. Tempat berangkat")
        c.drawString(x_no + pad_l, y5 - 10.2 * mm, "b. Tempat tujuan")
        c.drawString(x_mid + pad_l, y5 - 4.8 * mm, "a.  Jakarta")
        c.drawString(x_mid + pad_l, y5 - 10.2 * mm, f"b.  {trip['kota']}")

        # Row 7
        c.drawCentredString((x_left + x_no) / 2, y6 - 4.8 * mm, "7.")
        c.drawString(x_no + pad_l, y6 - 4.8 * mm, "a. Lamanya perjalanan dinas")
        c.drawString(x_no + pad_l, y6 - 10.2 * mm, "b. Tanggal berangkat")
        c.drawString(x_no + pad_l, y6 - 15.6 * mm, "c. Tanggal harus kembali")
        c.drawString(x_mid + pad_l, y6 - 4.8 * mm, f"a.  {trip['hari']} hari")
        c.drawString(x_mid + pad_l, y6 - 10.2 * mm, f"b.  {trip['tgl_berangkat']}")
        c.drawString(x_mid + pad_l, y6 - 15.6 * mm, f"c.  {trip['tgl_pulang']}")

        # Row 8
        c.drawCentredString((x_left + x_no) / 2, y8h + 2.0 * mm, "8.")
        c.drawString(x_no + pad_l, y8h + 2.0 * mm, "Pengikut   :   N a m a")
        c.drawCentredString((x_p1 + x_p2) / 2, y8h + 2.0 * mm, "Tanggal Lahir")
        c.drawCentredString((x_p2 + x_right) / 2, y8h + 2.0 * mm, "Keterangan")
        for k in range(1, 6):
            c.drawString(x_no + 3.5 * mm, y8h - k * 5.1 * mm, f"{k}.")

        # Row 9
        c.drawCentredString((x_left + x_no) / 2, y8b - 4.8 * mm, "9.")
        c.drawString(x_no + pad_l, y8b - 4.8 * mm, "Pembebanan Anggaran")
        c.drawString(x_no + pad_l, y8b - 10.0 * mm, "a. Instansi")
        c.drawString(x_no + pad_l, y8b - 14.8 * mm, "b. Akun")
        c.drawString(x_mid + pad_l, y8b - 10.0 * mm, f"a. {settings['instansi']}")
        c.drawString(x_mid + pad_l, y8b - 14.8 * mm, "b.")

        # Row 10
        c.drawCentredString((x_left + x_no) / 2, y10 + 2.3 * mm, "10.")
        c.drawString(x_no + pad_l, y10 + 2.3 * mm, "Keterangan Lain-lain")

        # Footer
        y_ft = y10 - 6.5 * mm
        c.setFont(f_reg, 7.8)
        c.drawString(x_left + 1.5 * mm, y_ft, "* Coret yang tidak perlu")
        x_sig = x_left + 92 * mm
        c.drawString(x_sig, y_ft, "Dikeluarkan di :   Jakarta")
        c.drawString(x_sig, y_ft - 7.5 * mm, f"Tanggal  :  {trip['tgl_st']}")
        ppk_cx = x_left + 132 * mm
        c.drawCentredString(ppk_cx, y_ft - 15.0 * mm, "Pejabat Pembuat Komitmen")
        c.drawCentredString(ppk_cx, y_bot + 7.5 * mm, settings["ppk_nama"])
        c.drawCentredString(ppk_cx, y_bot + 3.5 * mm, f"NIP. {settings['ppk_nip']}")
        c.showPage()

    c.save()
    return out_path


# =========================================================
# 3. DAFTAR PENGELUARAN RIIL (DPRill PDF)
# =========================================================
def build_dprill_pdf(trip: dict, participants: list, settings: dict, out_path: str):
    page_w, page_h = A4
    logo_img = ImageReader(io.BytesIO(get_logo_bytes()))
    c = canvas.Canvas(out_path, pagesize=A4)
    c.setTitle(f"DPRill - {trip['no_st']}")

    margin_l = 20 * mm
    x_right = page_w - 20 * mm
    transport = int(trip.get("transport_riil") or 0) or calc_trip_per_person(trip)["total"]

    for p in participants:
        y_top = page_h - 20 * mm
        hdr_cx = margin_l + 44 * mm
        logo_size = 20 * mm
        c.drawImage(logo_img, hdr_cx - logo_size / 2, y_top - logo_size, width=logo_size, height=logo_size, preserveAspectRatio=True, mask="auto")

        y = y_top - logo_size - 4.5 * mm
        c.setFont("Helvetica-Bold", 8.5)
        c.drawCentredString(hdr_cx, y, "KEMENTERIAN LINGKUNGAN HIDUP/")
        y -= 4.0 * mm
        c.drawCentredString(hdr_cx, y, "BADAN PENGENDALIAN LINGKUNGAN HIDUP")
        y -= 4.0 * mm
        c.drawCentredString(hdr_cx, y, "REPUBLIK INDONESIA")

        y -= 10.0 * mm
        draw_underline_text(c, page_w / 2, y, "DAFTAR PENGELUARAN RIIL", "Helvetica-Bold", 9.5, align="center")

        y -= 10.0 * mm
        c.setFont("Helvetica", 8.8)
        c.drawString(margin_l, y, "Yang bertanda tangan dibawah ini:")
        for lbl, val in [
            ("Nama", p["nama"]),
            ("NIP", p.get("nip") or "-"),
            ("Jabatan", p.get("jabatan_sppd") or "Staf Dit PB3"),
        ]:
            y -= 5.2 * mm
            c.drawString(margin_l, y, lbl)
            c.drawString(margin_l + 20 * mm, y, f":    {val}")

        y -= 5.8 * mm
        c.drawString(margin_l, y, "Berdasarkan Surat Perintah Perjalanan Dinas (SPPD)")
        y -= 5.2 * mm
        c.drawString(margin_l, y, "Nomor")
        c.drawString(margin_l + 20 * mm, y, f":    {trip['no_st']}        dengan ini kami nyatakan dengan sesungguhnya bahwa")

        y -= 9.0 * mm
        c.drawString(margin_l, y, "1.")
        c.drawString(margin_l + 15 * mm, y, "Biaya transport pegawai dan/atau biaya penginapan di bawah ini yang tidak dapat diperoleh bukti-bukti")
        y -= 4.5 * mm
        c.drawString(margin_l + 15 * mm, y, "pengeluarannya, meliputi:")

        y_tbl_top = y - 6.5 * mm
        y_hdr_bot = y_tbl_top - 6.5 * mm
        y_body_bot = y_hdr_bot - 54.0 * mm
        y_tot_bot = y_body_bot - 6.5 * mm
        x_c1 = margin_l + 15 * mm
        x_c2 = x_right - 34 * mm

        c.setLineWidth(0.75)
        c.rect(margin_l, y_tot_bot, x_right - margin_l, y_tbl_top - y_tot_bot)
        c.line(margin_l, y_hdr_bot, x_right, y_hdr_bot)
        c.line(margin_l, y_body_bot, x_right, y_body_bot)
        c.line(x_c1, y_body_bot, x_c1, y_tbl_top)
        c.line(x_c2, y_tot_bot, x_c2, y_tbl_top)

        c.setFont("Helvetica-Bold", 8.8)
        c.drawCentredString((margin_l + x_c1) / 2, y_hdr_bot + 2.0 * mm, "NO.")
        c.drawCentredString((x_c1 + x_c2) / 2, y_hdr_bot + 2.0 * mm, "U R A I A N")
        c.drawCentredString((x_c2 + x_right) / 2, y_hdr_bot + 2.0 * mm, "J U M L A H")

        c.setFont("Helvetica", 8.8)
        yr = y_hdr_bot - 9.0 * mm
        c.drawString(x_c1 + 2.5 * mm, yr, "Transport")
        c.drawCentredString(x_c1 + 68 * mm, yr, "1")
        c.drawCentredString(x_c1 + 85 * mm, yr, "1")
        c.drawString(x_c1 + 92 * mm, yr, "hari")
        c.drawString(x_c2 - 22 * mm, yr, "Rp")
        c.drawRightString(x_c2 - 2.5 * mm, yr, fmt_dot(transport))
        c.drawString(x_c2 + 2.5 * mm, yr, "Rp")
        c.drawRightString(x_right - 2.5 * mm, yr, f"{fmt_dot(transport)} ,-")

        c.setFont("Helvetica-Bold", 8.8)
        c.drawCentredString((margin_l + x_c2) / 2, y_tot_bot + 2.0 * mm, "Jumlah")
        c.drawString(x_c2 + 2.5 * mm, y_tot_bot + 2.0 * mm, "Rp")
        c.drawRightString(x_right - 4.0 * mm, y_tot_bot + 2.0 * mm, fmt_dot(transport))

        y = y_tot_bot - 7.5 * mm
        c.setFont("Helvetica", 8.8)
        c.drawString(margin_l, y, "2.")
        c.drawString(margin_l + 15 * mm, y, "Jumlah uang tersebut pada angka 1 diatas benar-benar dikeluarkan untuk pelaksanaan Perjalanan")
        y -= 4.5 * mm
        c.drawString(margin_l + 15 * mm, y, "dinas dimaksud dan apabila dikemudian hari terdapat kelebihan atas pembayaran, kami bersedia untuk")
        y -= 4.5 * mm
        c.drawString(margin_l + 15 * mm, y, "menyetorkan kelebihan tersebut ke Kas Negara")

        y -= 11.0 * mm
        c.drawString(margin_l, y, "Demikian pernyataan ini kami buat dengan sebenarnya. Untuk dipergunakan sebagaimana mestinya")

        x_sig_r = margin_l + 104 * mm
        y_sig = y - 10.0 * mm
        c.drawString(x_sig_r, y_sig, "Jakarta,")
        y_role = y_sig - 5.0 * mm
        c.drawString(margin_l, y_role, "Pejabat Pembuat Komitmen")
        c.drawString(x_sig_r, y_role, "Yang melakukan perjalanan dinas,")

        y_name = y_role - 23.0 * mm
        draw_underline_text(c, margin_l, y_name, settings["ppk_nama"], "Helvetica", 8.8)
        draw_underline_text(c, x_sig_r, y_name, p["nama"], "Helvetica", 8.8)

        y_nip = y_name - 4.8 * mm
        c.setFont("Helvetica", 8.8)
        c.drawString(margin_l, y_nip, f"NIP. {settings['ppk_nip']}")
        c.drawString(x_sig_r, y_nip, f"NIP.   {p['nip']}" if p.get("nip") else "NIP.")
        c.showPage()

    c.save()
    return out_path


# =========================================================
# 4. DAFTAR NOMINATIF (PDF + XLSX)
# =========================================================
def build_nominatif_pdf(trip: dict, participants: list, settings: dict, out_path: str):
    page_w, page_h = landscape(A4)
    c = canvas.Canvas(out_path, pagesize=landscape(A4))
    c.setTitle(f"Daftar Nominatif - {trip['no_st']}")

    margin_x = 16 * mm
    tbl_w = page_w - 2 * margin_x
    col_mm = [9, 52, 11, 22, 24, 24, 8, 7, 5, 20, 21, 20, 20, 22]
    scale = tbl_w / (sum(col_mm) * mm)
    cx = [margin_x]
    for w in col_mm:
        cx.append(cx[-1] + w * mm * scale)

    calc = calc_trip_per_person(trip)
    uh_val = calc["uh"]
    persen = int(trip.get("persen") or 60)

    y = page_h - 20 * mm
    center_x = page_w / 2.0
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(center_x, y, "DAFTAR NOMINATIF PERJALANAN DINAS LUAR KOTA")
    y -= 5.2 * mm
    c.setFont("Helvetica", 9.5)
    c.drawCentredString(center_x, y, trip["kegiatan"])
    y -= 4.8 * mm
    c.drawCentredString(center_x, y, settings["satker"])

    y_top = y - 8 * mm
    y_h1 = y_top - 6.5 * mm
    y_h2 = y_h1 - 9.5 * mm

    c.setLineWidth(0.65)
    c.rect(cx[0], y_h2, cx[14] - cx[0], 16.0 * mm)
    c.line(cx[6], y_h1, cx[13], y_h1)
    for i in [1, 2, 3, 4, 5, 6, 13]:
        c.line(cx[i], y_h2, cx[i], y_top)
    for i in [11, 12]:
        c.line(cx[i], y_h2, cx[i], y_h1)

    c.setFont("Helvetica-Bold", 8.5)
    mid_hdr = (y_top + y_h2) / 2.0 - 1.2 * mm
    c.drawCentredString((cx[0] + cx[1]) / 2, mid_hdr, "No")
    c.drawCentredString((cx[1] + cx[2]) / 2, mid_hdr, "Nama Penerima")
    c.drawCentredString((cx[2] + cx[3]) / 2, mid_hdr, "Gol")
    c.drawCentredString((cx[3] + cx[4]) / 2, mid_hdr, "Tujuan")
    c.drawCentredString((cx[4] + cx[5]) / 2, mid_hdr + 1.8 * mm, "Tanggal")
    c.drawCentredString((cx[4] + cx[5]) / 2, mid_hdr - 2.0 * mm, "Berangkat")
    c.drawCentredString((cx[5] + cx[6]) / 2, mid_hdr + 1.8 * mm, "Tanggal")
    c.drawCentredString((cx[5] + cx[6]) / 2, mid_hdr - 2.0 * mm, "Pulang")
    c.drawCentredString((cx[6] + cx[13]) / 2, y_h1 + 2.0 * mm, "Biaya Perjalanan Dinas")
    c.drawCentredString((cx[13] + cx[14]) / 2, mid_hdr, "Jumlah")

    c.setFont("Helvetica-Bold", 8.2)
    c.drawCentredString((cx[6] + cx[11]) / 2, y_h2 + 3.5 * mm, f"Uang Harian ({persen}%)")
    c.drawCentredString((cx[11] + cx[12]) / 2, y_h2 + 5.3 * mm, "Taksi")
    c.drawCentredString((cx[11] + cx[12]) / 2, y_h2 + 1.8 * mm, "Berangkat")
    c.drawCentredString((cx[12] + cx[13]) / 2, y_h2 + 5.3 * mm, "Taksi")
    c.drawCentredString((cx[12] + cx[13]) / 2, y_h2 + 1.8 * mm, "Pulang")

    row_h = 6.8 * mm
    y_cur = y_h2
    grand_tot = 0
    c.setFont("Helvetica", 8.5)
    for idx, p in enumerate(participants, start=1):
        y_next = y_cur - row_h
        grand_tot += uh_val
        c.rect(cx[0], y_next, cx[14] - cx[0], row_h)
        for i in [1, 2, 3, 4, 5, 6, 10, 11, 12, 13]:
            c.line(cx[i], y_next, cx[i], y_cur)
        ty = y_next + 2.2 * mm
        c.drawCentredString((cx[0] + cx[1]) / 2, ty, str(idx))
        c.drawString(cx[1] + 2 * mm, ty, p["nama"])
        c.drawCentredString((cx[2] + cx[3]) / 2, ty, p.get("gol") or "")
        c.drawCentredString((cx[3] + cx[4]) / 2, ty, trip["kota"])
        c.drawCentredString((cx[4] + cx[5]) / 2, ty, trip["tgl_berangkat"])
        c.drawCentredString((cx[5] + cx[6]) / 2, ty, trip["tgl_pulang"])
        c.drawCentredString((cx[6] + cx[7]) / 2, ty, str(trip["hari"]))
        c.drawCentredString((cx[7] + cx[8]) / 2, ty, "hr")
        c.drawCentredString((cx[8] + cx[9]) / 2, ty, "x")
        c.drawRightString(cx[10] - 1.5 * mm, ty, fmt_comma(trip["tarif"]))
        c.drawRightString(cx[11] - 1.5 * mm, ty, fmt_comma(uh_val))
        c.drawRightString(cx[14] - 1.5 * mm, ty, fmt_comma(uh_val))
        y_cur = y_next

    y_tot = y_cur - row_h
    c.rect(cx[0], y_tot, cx[14] - cx[0], row_h)
    for i in [10, 11, 12, 13]:
        c.line(cx[i], y_tot, cx[i], y_cur)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString((cx[0] + cx[10]) / 2, y_tot + 2.2 * mm, "Jumlah")
    c.drawRightString(cx[11] - 1.5 * mm, y_tot + 2.2 * mm, fmt_comma(grand_tot))
    c.drawRightString(cx[14] - 1.5 * mm, y_tot + 2.2 * mm, fmt_comma(grand_tot))

    x_sig = cx[11]
    y_sig = y_tot - 12 * mm
    bulan_tahun = " ".join(trip["tgl_st"].split()[-2:]) if len(trip["tgl_st"].split()) >= 2 else "Desember 2026"
    c.setFont("Helvetica", 8.8)
    c.drawString(x_sig, y_sig, f"Jakarta, {bulan_tahun}")
    c.drawString(x_sig, y_sig - 4.5 * mm, "Pemegang Uang Muka")
    c.drawString(x_sig, y_sig - 9.0 * mm, "Direktorat Pengelolaan B3")
    c.drawString(x_sig, y_sig - 28.0 * mm, settings["pum_nama"])
    c.drawString(x_sig, y_sig - 32.5 * mm, f"NIP. {settings['pum_nip']}")
    c.showPage()
    c.save()
    return out_path


def build_nominatif_xlsx(trip: dict, participants: list, settings: dict, out_path: str):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = safe_slug(trip["perusahaan"])[:31] or "Nominatif"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4

    thin = Side(border_style="thin", color="000000")
    border_all = Border(left=thin, right=thin, top=thin, bottom=thin)
    f_title = Font(name="Arial", size=11, bold=True)
    f_sub = Font(name="Arial", size=10)
    f_hdr = Font(name="Arial", size=10, bold=True)
    f_reg = Font(name="Arial", size=10)
    f_bold = Font(name="Arial", size=10, bold=True)
    al_c = Alignment(horizontal="center", vertical="center", wrap_text=True)
    al_l = Alignment(horizontal="left", vertical="center", wrap_text=True)
    al_r = Alignment(horizontal="right", vertical="center")

    for col, w in {"A": 5, "B": 28, "C": 6, "D": 14, "E": 15, "F": 15, "G": 5, "H": 4.5, "I": 3.5, "J": 12, "K": 13, "L": 14, "M": 14, "N": 15}.items():
        ws.column_dimensions[col].width = w

    ws.merge_cells("A1:N1"); ws["A1"] = "DAFTAR NOMINATIF PERJALANAN DINAS LUAR KOTA"; ws["A1"].font = f_title; ws["A1"].alignment = al_c
    ws.merge_cells("A2:N2"); ws["A2"] = trip["kegiatan"]; ws["A2"].font = f_sub; ws["A2"].alignment = al_c
    ws.merge_cells("A3:N3"); ws["A3"] = settings["satker"]; ws["A3"].font = f_sub; ws["A3"].alignment = al_c

    for col in ["A", "B", "C", "D", "E", "F", "N"]:
        ws.merge_cells(f"{col}5:{col}6")
    ws.merge_cells("G5:M5"); ws.merge_cells("G6:K6")

    persen = int(trip.get("persen") or 60)
    for coord, val in {
        "A5": "No", "B5": "Nama Penerima", "C5": "Gol", "D5": "Tujuan",
        "E5": "Tanggal Berangkat", "F5": "Tanggal Pulang",
        "G5": "Biaya Perjalanan Dinas", "N5": "Jumlah",
        "G6": f"Uang Harian ({persen}%)", "L6": "Taksi Berangkat", "M6": "Taksi Pulang",
    }.items():
        ws[coord] = val; ws[coord].font = f_hdr; ws[coord].alignment = al_c

    for r in (5, 6):
        for ci in range(1, 15):
            ws.cell(r, ci).border = border_all

    start_r = 7
    for idx, p in enumerate(participants, start=1):
        r = start_r + idx - 1
        ws.cell(r, 1, idx).alignment = al_c
        ws.cell(r, 2, p["nama"]).alignment = al_l
        ws.cell(r, 3, p.get("gol") or "").alignment = al_c
        ws.cell(r, 4, trip["kota"]).alignment = al_c
        ws.cell(r, 5, trip["tgl_berangkat"]).alignment = al_c
        ws.cell(r, 6, trip["tgl_pulang"]).alignment = al_c
        ws.cell(r, 7, int(trip["hari"])).alignment = al_c
        ws.cell(r, 8, "hr").alignment = al_c
        ws.cell(r, 9, "x").alignment = al_c
        c_trf = ws.cell(r, 10, int(trip["tarif"])); c_trf.alignment = al_r; c_trf.number_format = "#,##0"
        c_uh = ws.cell(r, 11, f"=G{r}*J{r}*{persen}%"); c_uh.alignment = al_r; c_uh.number_format = "#,##0"
        ws.cell(r, 12, None).number_format = "#,##0"
        ws.cell(r, 13, None).number_format = "#,##0"
        c_jml = ws.cell(r, 14, f"=SUM(K{r}:M{r})"); c_jml.alignment = al_r; c_jml.number_format = "#,##0"
        for ci in range(1, 15):
            ws.cell(r, ci).font = f_reg; ws.cell(r, ci).border = border_all

    tot_r = start_r + len(participants)
    ws.merge_cells(f"A{tot_r}:J{tot_r}")
    ws.cell(tot_r, 1, "Jumlah").alignment = al_c; ws.cell(tot_r, 1).font = f_bold
    for col_i, col_l in [(11, "K"), (12, "L"), (13, "M"), (14, "N")]:
        cell = ws.cell(tot_r, col_i, f"=SUM({col_l}{start_r}:{col_l}{tot_r-1})")
        cell.font = f_bold; cell.alignment = al_r; cell.number_format = "#,##0"
    for ci in range(1, 15):
        ws.cell(tot_r, ci).border = border_all

    sr = tot_r + 3
    bulan_tahun = " ".join(trip["tgl_st"].split()[-2:]) if len(trip["tgl_st"].split()) >= 2 else "Desember 2026"
    for off, txt in [(0, f"Jakarta, {bulan_tahun}"), (1, "Pemegang Uang Muka"), (2, "Direktorat Pengelolaan B3"), (6, settings["pum_nama"]), (7, f"NIP. {settings['pum_nip']}")]:
        ws.merge_cells(f"L{sr+off}:N{sr+off}")
        ws.cell(sr + off, 12, txt).font = f_reg

    wb.save(out_path)
    return out_path


# =========================================================
# 5. LAPORAN PERJALANAN DINAS (PDF 3-4 hal + auto-crop GPS)
# =========================================================
def build_laporan_pdf(trip: dict, participants: list, settings: dict, photo_paths: list, out_path: str, crop_gps: bool = False):
    page_w, page_h = A4
    logo_bytes = get_logo_bytes()

    def draw_border(cv, doc):
        cv.saveState()
        cv.setStrokeColor(colors.black)
        cv.setLineWidth(2.6)
        cv.rect(10 * mm, 10 * mm, page_w - 20 * mm, page_h - 20 * mm)
        cv.setLineWidth(0.75)
        cv.rect(13.5 * mm, 13.5 * mm, page_w - 27 * mm, page_h - 27 * mm)
        cv.restoreState()

    doc = SimpleDocTemplate(out_path, pagesize=A4, leftMargin=21 * mm, rightMargin=21 * mm, topMargin=20 * mm, bottomMargin=20 * mm)
    body_w = page_w - 42 * mm

    s_title = ParagraphStyle("T", fontName="Helvetica-Bold", fontSize=16, leading=20)
    s_norm = ParagraphStyle("N", fontName="Helvetica", fontSize=10, leading=14)
    s_just = ParagraphStyle("J", fontName="Helvetica", fontSize=10, leading=14, alignment=TA_JUSTIFY)
    s_bold = ParagraphStyle("B", fontName="Helvetica-Bold", fontSize=10, leading=14)
    s_hdr = ParagraphStyle("H", fontName="Helvetica-Bold", fontSize=10, leading=13, alignment=TA_CENTER)
    s_tc = ParagraphStyle("TC", fontName="Helvetica", fontSize=10, leading=13, alignment=TA_CENTER)
    s_tl = ParagraphStyle("TL", fontName="Helvetica", fontSize=10, leading=13)
    s_cap = ParagraphStyle("C", fontName="Helvetica", fontSize=10, leading=13, alignment=TA_CENTER)
    s_ind = ParagraphStyle("I", fontName="Helvetica", fontSize=10, leading=14, alignment=TA_JUSTIFY, leftIndent=6 * mm)
    s_num = ParagraphStyle("Num", fontName="Helvetica", fontSize=10, leading=14, alignment=TA_JUSTIFY, leftIndent=12 * mm, firstLineIndent=-5 * mm)
    s_sub = ParagraphStyle("Sub", fontName="Helvetica", fontSize=10, leading=14, alignment=TA_JUSTIFY, leftIndent=18 * mm, firstLineIndent=-5 * mm)

    story = []
    hdr_tbl = Table([[RLImage(io.BytesIO(logo_bytes), width=26 * mm, height=26 * mm), Paragraph("<u>LAPORAN PERJALANAN DINAS</u>", s_title)]], colWidths=[34 * mm, body_w - 34 * mm])
    hdr_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 6 * mm))

    meta_rows = []
    for i, p in enumerate(participants, start=1):
        meta_rows.append([Paragraph("Nama" if i == 1 else "", s_norm), Paragraph(":" if i == 1 else "", s_norm), Paragraph(f"{i}. {p['nama']}", s_norm), Paragraph(f"NIP. {p['nip']}" if p.get("nip") else "NIP. -", s_norm)])
    mt = Table(meta_rows, colWidths=[26 * mm, 5 * mm, 78 * mm, body_w - 109 * mm])
    mt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    story.append(mt)

    tgl_pel = trip["tgl_berangkat"] if trip["tgl_berangkat"] == trip["tgl_pulang"] else f"{trip['tgl_berangkat']} s.d. {trip['tgl_pulang']}"
    m2 = Table([
        [Paragraph(a, s_norm), Paragraph(":", s_norm), Paragraph(b, s_just)]
        for a, b in [("Tanggal", tgl_pel), ("Tujuan", f"{trip['kota']}, {trip['provinsi']}"), ("Kendaraan", "Kendaraan Umum"), ("Keperluan", trip["kegiatan"])]
    ], colWidths=[26 * mm, 5 * mm, body_w - 31 * mm])
    m2.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
    story.append(m2)
    story.append(Spacer(1, 5 * mm))

    story.append(Paragraph("<b><u>Hasil Kunjungan Lapangan</u></b>", s_bold))
    story.append(Spacer(1, 2.5 * mm))
    story.append(Paragraph("<b>1.  Dasar Pelaksanaan/Sumber Dana:</b>", s_bold))
    story.append(Paragraph(f"a.  Surat Tugas Direktur Pengelolaan B3 Nomor: {trip['no_st']} tanggal {trip['tgl_st']}.", s_num))
    story.append(Paragraph(f"b.  DIPA {settings['satker']} Tahun Anggaran 2026.", s_num))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("<b>2.  Tim Verifikasi Lapangan</b>", s_bold))
    story.append(Spacer(1, 2 * mm))
    tdata = [[Paragraph("No", s_hdr), Paragraph("Nama", s_hdr), Paragraph("Jabatan", s_hdr)]]
    for i, p in enumerate(participants, start=1):
        tdata.append([Paragraph(str(i), s_tc), Paragraph(p["nama"], s_tl), Paragraph(p.get("jabatan_sppd") or "Staf Direktorat Pengelolaan B3", s_tl)])
    tt = Table(tdata, colWidths=[12 * mm, 56 * mm, body_w - 74 * mm])
    tt.hAlign = "RIGHT"
    tt.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.75, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)]))
    story.append(tt)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("<b>3.  Tujuan Pelaksanaan:</b>", s_bold))
    story.append(Paragraph(trip["kegiatan"] + ".", s_ind))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(f"<b>4.  Waktu Pelaksanaan:</b> {tgl_pel}", s_norm))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("<b>5.  Hasil Perjalanan Dinas</b>", s_bold))
    story.append(Paragraph(f"<b><u>Pelaksanaan ({tgl_pel})</u></b>", s_ind))
    story.append(Spacer(1, 2 * mm))

    hasil_custom = (trip.get("hasil_laporan") or "").strip()
    if hasil_custom:
        for line in hasil_custom.splitlines():
            if line.strip():
                story.append(Paragraph(line.strip(), s_ind))
                story.append(Spacer(1, 1.5 * mm))
    else:
        story.append(Paragraph(f"Tim melaksanakan koordinasi dan verifikasi lapangan bersama perwakilan/PIC {trip['perusahaan']} di {trip['kota']}, {trip['provinsi']} sesuai ruang lingkup tugas yang ditetapkan.", s_ind))
        story.append(Spacer(1, 2 * mm))
        for idx_i, pt in enumerate([
            f"Kegiatan diawali dengan koordinasi dan penyampaian maksud serta tujuan kunjungan lapangan kepada PIC {trip['perusahaan']}.",
            "Dilakukan pemeriksaan kelengkapan dokumen administrasi, prosedur operasional baku (SOP), serta pencocokan data teknis di lapangan.",
            "Tim meninjau langsung fasilitas, tata kelola penyimpanan/pengelolaan, dan penerapan aspek keselamatan kerja serta tanggap darurat.",
            "Seluruh catatan temuan dan rencana tindak lanjut telah dibahas bersama pihak terkait dan menjadi bahan evaluasi Direktorat Pengelolaan B3 KLH/BPLH.",
        ], start=1):
            story.append(Paragraph(f"{idx_i}.  {pt}", s_num))
            story.append(Spacer(1, 1.2 * mm))

    # Photos (with optional GPS Map Camera card auto-crop)
    valid_photos = [p for p in photo_paths if os.path.exists(p)]
    if valid_photos:
        tbl_w = body_w - 6 * mm
        col_w = tbl_w / 2.0
        max_w, max_h = col_w - 6 * mm, 56 * mm
        rows = [[Paragraph(f"Dokumentasi {trip['perusahaan']} ({trip['kota']})", s_cap), ""]]
        style_cmds = [
            ("SPAN", (0, 0), (1, 0)),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.black),
            ("LINEBELOW", (0, 0), (1, 0), 0.75, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 1), (-1, -2), "CENTER"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]

        def load_rl_photo(path, mw, mh):
            with PILImage.open(path) as im:
                im = im.convert("RGB")
                w, h = im.size
                if crop_gps:
                    cut = 0.695 if h > w else 0.595
                    im = im.crop((0, 0, w, int(h * cut)))
                    w, h = im.size
                buf = io.BytesIO()
                im.save(buf, "JPEG", quality=88)
                buf.seek(0)
            ratio = min(mw / w, mh / h)
            return RLImage(buf, width=w * ratio, height=h * ratio)

        for i in range(0, len(valid_photos), 2):
            r_idx = len(rows)
            if i + 1 < len(valid_photos):
                rows.append([load_rl_photo(valid_photos[i], max_w, max_h), load_rl_photo(valid_photos[i + 1], max_w, max_h)])
            else:
                rows.append([load_rl_photo(valid_photos[i], max_w * 1.15, max_h), ""])
                style_cmds.append(("SPAN", (0, r_idx), (1, r_idx)))

        cap_i = len(rows)
        rows.append([Paragraph(f"Dokumentasi Kegiatan — {trip['perusahaan']}, {trip['kota']}", s_cap), ""])
        style_cmds.append(("SPAN", (0, cap_i), (1, cap_i)))
        style_cmds.append(("LINEABOVE", (0, cap_i), (1, cap_i), 0.75, colors.black))

        doc_tbl = Table(rows, colWidths=[col_w, col_w], repeatRows=1)
        doc_tbl.hAlign = "RIGHT"
        doc_tbl.setStyle(TableStyle(style_cmds))

        if len(valid_photos) <= 6:
            story.append(Spacer(1, 3 * mm))
            story.append(KeepTogether([Paragraph("<b>6.  Dokumentasi</b>", s_bold), Spacer(1, 2 * mm), doc_tbl]))
        else:
            story.append(PageBreak())
            story.append(Paragraph("<b>6.  Dokumentasi</b>", s_bold))
            story.append(Spacer(1, 2 * mm))
            story.append(doc_tbl)

    doc.build(story, onFirstPage=draw_border, onLaterPages=draw_border)
    return out_path
