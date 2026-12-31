#!/usr/bin/env python3
"""SPJ & SPPD PB3 Local Web Server (Zero external web frameworks, LAN-ready)."""

import base64
import json
import mimetypes
import os
import socket
import sqlite3
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from generators import (
    build_dprill_pdf,
    build_laporan_pdf,
    build_nominatif_pdf,
    build_nominatif_xlsx,
    build_rincian_pdf,
    build_sppd_depan_pdf,
    calc_trip_per_person,
    safe_slug,
)
from seed_data import DEFAULT_EMPLOYEES, DEFAULT_SBU, DEFAULT_SETTINGS, DEFAULT_TRIPS

APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(APP_DIR, "static")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")
OUTPUT_DIR = os.path.join(APP_DIR, "outputs")
PRINT_TIMPA_DIR = os.path.abspath(os.path.join(APP_DIR, "..", "sppd", "app"))
DB_PATH = os.path.join(APP_DIR, "spj_pb3.db")


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    conn = get_db()
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT UNIQUE NOT NULL,
            nip TEXT DEFAULT '',
            gol TEXT DEFAULT '',
            jabatan_st TEXT DEFAULT '',
            jabatan_sppd TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS sbu_rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provinsi TEXT UNIQUE NOT NULL,
            luar_kota INTEGER NOT NULL,
            dalam_kota INTEGER NOT NULL,
            diklat INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            no_st TEXT NOT NULL,
            tgl_st TEXT NOT NULL,
            tgl_berangkat TEXT NOT NULL,
            tgl_pulang TEXT NOT NULL,
            hari INTEGER NOT NULL DEFAULT 1,
            perusahaan TEXT NOT NULL,
            kota TEXT NOT NULL,
            provinsi TEXT NOT NULL,
            mode_tarif TEXT NOT NULL DEFAULT 'luar_kota',
            tarif INTEGER NOT NULL DEFAULT 430000,
            persen INTEGER NOT NULL DEFAULT 60,
            transport_riil INTEGER NOT NULL DEFAULT 0,
            uang_rapat INTEGER NOT NULL DEFAULT 0,
            kegiatan TEXT NOT NULL,
            narasi_biaya TEXT DEFAULT '',
            hasil_laporan TEXT DEFAULT '',
            status TEXT DEFAULT 'Draft',
            peserta_json TEXT NOT NULL DEFAULT '[]',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS trip_photos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trip_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            filepath TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # Seed settings
    for k, v in DEFAULT_SETTINGS.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    # Seed employees
    if cur.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 0:
        cur.executemany(
            "INSERT OR IGNORE INTO employees (nama, nip, gol, jabatan_st, jabatan_sppd) VALUES (?, ?, ?, ?, ?)",
            DEFAULT_EMPLOYEES,
        )

    # Seed SBU 38 provinces
    if cur.execute("SELECT COUNT(*) FROM sbu_rates").fetchone()[0] == 0:
        cur.executemany(
            "INSERT OR IGNORE INTO sbu_rates (provinsi, luar_kota, dalam_kota, diklat) VALUES (?, ?, ?, ?)",
            DEFAULT_SBU,
        )

    # Seed initial trips
    if cur.execute("SELECT COUNT(*) FROM trips").fetchone()[0] == 0:
        for t in DEFAULT_TRIPS:
            cur.execute(
                """INSERT INTO trips
                   (no_st, tgl_st, tgl_berangkat, tgl_pulang, hari, perusahaan, kota, provinsi,
                    mode_tarif, tarif, persen, transport_riil, uang_rapat, kegiatan, narasi_biaya, status, peserta_json)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    t["no_st"], t["tgl_st"], t["tgl_berangkat"], t["tgl_pulang"], t["hari"],
                    t["perusahaan"], t["kota"], t["provinsi"], t["mode_tarif"], t["tarif"],
                    t["persen"], t["transport_riil"], t["uang_rapat"], t["kegiatan"],
                    t["narasi_biaya"], t["status"], json.dumps(t["peserta"]),
                ),
            )

    conn.commit()
    conn.close()


def fetch_settings(conn) -> dict:
    return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()}


def resolve_participants(conn, peserta_names: list) -> list:
    emp_map = {r["nama"]: dict(r) for r in conn.execute("SELECT * FROM employees").fetchall()}
    out = []
    for name in peserta_names:
        if name in emp_map:
            out.append(emp_map[name])
        else:
            out.append({"nama": name, "nip": "", "gol": "", "jabatan_st": "-", "jabatan_sppd": "Staf Dit Pengelolaan B3"})
    return out


class SPJHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Keep console clean

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, download_name=None, inline=False):
        if not os.path.isfile(path):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        ctype, _ = mimetypes.guess_type(path)
        ctype = ctype or "application/octet-stream"
        with open(path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if download_name:
            disp = "inline" if inline else "attachment"
            self.send_header("Content-Disposition", f'{disp}; filename="{download_name}"')
        self.end_headers()
        self.wfile.write(data)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        # API routes
        if path == "/api/overview":
            return self.handle_overview()
        if path == "/api/trips":
            return self.handle_list_trips()
        if path == "/api/employees":
            conn = get_db()
            rows = [dict(r) for r in conn.execute("SELECT * FROM employees ORDER BY id ASC").fetchall()]
            conn.close()
            return self.send_json(rows)
        if path == "/api/sbu":
            conn = get_db()
            rows = [dict(r) for r in conn.execute("SELECT * FROM sbu_rates ORDER BY id ASC").fetchall()]
            conn.close()
            return self.send_json(rows)
        if path == "/api/settings":
            conn = get_db()
            s = fetch_settings(conn)
            conn.close()
            return self.send_json(s)
        if path.startswith("/api/trips/") and "/generate/" in path:
            # /api/trips/<id>/generate/<module>
            parts = path.strip("/").split("/")
            if len(parts) == 5:
                return self.handle_generate(int(parts[2]), parts[4], qs)
        if path.startswith("/api/trips/") and path.endswith("/photos"):
            parts = path.strip("/").split("/")
            if len(parts) == 4:
                conn = get_db()
                rows = [dict(r) for r in conn.execute("SELECT id, filename FROM trip_photos WHERE trip_id=? ORDER BY id", (int(parts[2]),)).fetchall()]
                conn.close()
                return self.send_json(rows)

        # Print Timpa embedded app
        if path == "/print-timpa" or path == "/print-timpa/":
            return self.send_file(os.path.join(PRINT_TIMPA_DIR, "index.html"))
        if path.startswith("/print-timpa/"):
            rel = path[len("/print-timpa/"):].lstrip("/")
            full = os.path.abspath(os.path.join(PRINT_TIMPA_DIR, rel))
            if full.startswith(PRINT_TIMPA_DIR):
                return self.send_file(full)

        # Static frontend
        if path == "/" or path == "":
            return self.send_file(os.path.join(STATIC_DIR, "index.html"))
        rel = path.lstrip("/")
        full = os.path.abspath(os.path.join(STATIC_DIR, rel))
        if full.startswith(STATIC_DIR) and os.path.isfile(full):
            return self.send_file(full)
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/trips":
            return self.handle_create_trip()
        if path == "/api/employees":
            return self.handle_create_employee()
        if path == "/api/settings":
            return self.handle_save_settings()
        if path.startswith("/api/trips/") and path.endswith("/photos"):
            parts = path.strip("/").split("/")
            if len(parts) == 4:
                return self.handle_upload_photo(int(parts[2]))
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/trips/"):
            trip_id = int(path.strip("/").split("/")[2])
            return self.handle_update_trip(trip_id)
        if path.startswith("/api/sbu/"):
            sbu_id = int(path.strip("/").split("/")[2])
            return self.handle_update_sbu(sbu_id)
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/trips/"):
            trip_id = int(path.strip("/").split("/")[2])
            conn = get_db()
            conn.execute("DELETE FROM trips WHERE id=?", (trip_id,))
            conn.execute("DELETE FROM trip_photos WHERE trip_id=?", (trip_id,))
            conn.commit()
            conn.close()
            return self.send_json({"ok": True})
        if path.startswith("/api/employees/"):
            emp_id = int(path.strip("/").split("/")[2])
            conn = get_db()
            conn.execute("DELETE FROM employees WHERE id=?", (emp_id,))
            conn.commit()
            conn.close()
            return self.send_json({"ok": True})
        if path.startswith("/api/photos/"):
            pid = int(path.strip("/").split("/")[2])
            conn = get_db()
            row = conn.execute("SELECT filepath FROM trip_photos WHERE id=?", (pid,)).fetchone()
            if row and os.path.exists(row["filepath"]):
                try:
                    os.remove(row["filepath"])
                except OSError:
                    pass
            conn.execute("DELETE FROM trip_photos WHERE id=?", (pid,))
            conn.commit()
            conn.close()
            return self.send_json({"ok": True})
        self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    # ---- Handlers ----
    def handle_overview(self):
        conn = get_db()
        trips = [dict(r) for r in conn.execute("SELECT * FROM trips ORDER BY id DESC").fetchall()]
        emp_count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        sbu_count = conn.execute("SELECT COUNT(*) FROM sbu_rates").fetchone()[0]
        conn.close()

        total_sppd = 0
        total_budget = 0
        done_count = 0
        by_prov = {}
        trip_series = []

        for t in trips:
            peserta = json.loads(t["peserta_json"] or "[]")
            n = len(peserta)
            total_sppd += n
            calc = calc_trip_per_person(t)
            sub_total = calc["total"] * n
            total_budget += sub_total
            if t["status"] == "Selesai":
                done_count += 1
            prov = t["provinsi"]
            by_prov[prov] = by_prov.get(prov, 0) + sub_total
            trip_series.append({"label": t["perusahaan"][:14], "total": sub_total, "peserta": n})

        completion_pct = int(round((done_count / len(trips) * 100))) if trips else 0
        port = self.server.server_address[1]
        lan_ip = get_lan_ip()
        return self.send_json({
            "total_st": len(trips),
            "done_st": done_count,
            "completion_pct": completion_pct,
            "total_sppd": total_sppd,
            "total_budget": total_budget,
            "emp_count": emp_count,
            "sbu_count": sbu_count,
            "by_prov": by_prov,
            "trip_series": list(reversed(trip_series))[:8],
            "lan_url": f"http://{lan_ip}:{port}",
        })

    def handle_list_trips(self):
        conn = get_db()
        rows = [dict(r) for r in conn.execute("SELECT * FROM trips ORDER BY id DESC").fetchall()]
        for r in rows:
            r["peserta"] = json.loads(r["peserta_json"] or "[]")
            calc = calc_trip_per_person(r)
            r["biaya_per_orang"] = calc["total"]
            r["total_biaya"] = calc["total"] * len(r["peserta"])
            r["photo_count"] = conn.execute("SELECT COUNT(*) FROM trip_photos WHERE trip_id=?", (r["id"],)).fetchone()[0]
        conn.close()
        return self.send_json(rows)

    def handle_create_trip(self):
        data = self.read_json_body()
        conn = get_db()
        cur = conn.cursor()
        cur.execute(
            """INSERT INTO trips
               (no_st, tgl_st, tgl_berangkat, tgl_pulang, hari, perusahaan, kota, provinsi,
                mode_tarif, tarif, persen, transport_riil, uang_rapat, kegiatan, narasi_biaya, hasil_laporan, status, peserta_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data.get("no_st", "").strip(),
                data.get("tgl_st", "").strip(),
                data.get("tgl_berangkat", "").strip(),
                data.get("tgl_pulang", "").strip(),
                int(data.get("hari", 1)),
                data.get("perusahaan", "").strip(),
                data.get("kota", "").strip(),
                data.get("provinsi", "Jawa Barat").strip(),
                data.get("mode_tarif", "luar_kota"),
                int(data.get("tarif", 430000)),
                int(data.get("persen", 60)),
                int(data.get("transport_riil", 0)),
                int(data.get("uang_rapat", 0)),
                data.get("kegiatan", "").strip(),
                data.get("narasi_biaya", "").strip(),
                data.get("hasil_laporan", "").strip(),
                data.get("status", "Draft"),
                json.dumps(data.get("peserta", [])),
            ),
        )
        new_id = cur.lastrowid
        conn.commit()
        conn.close()
        return self.send_json({"id": new_id, "ok": True}, status=201)

    def handle_update_trip(self, trip_id: int):
        data = self.read_json_body()
        conn = get_db()
        conn.execute(
            """UPDATE trips SET
               no_st=?, tgl_st=?, tgl_berangkat=?, tgl_pulang=?, hari=?, perusahaan=?, kota=?, provinsi=?,
               mode_tarif=?, tarif=?, persen=?, transport_riil=?, uang_rapat=?, kegiatan=?, narasi_biaya=?,
               hasil_laporan=?, status=?, peserta_json=?
               WHERE id=?""",
            (
                data.get("no_st", "").strip(),
                data.get("tgl_st", "").strip(),
                data.get("tgl_berangkat", "").strip(),
                data.get("tgl_pulang", "").strip(),
                int(data.get("hari", 1)),
                data.get("perusahaan", "").strip(),
                data.get("kota", "").strip(),
                data.get("provinsi", "Jawa Barat").strip(),
                data.get("mode_tarif", "luar_kota"),
                int(data.get("tarif", 430000)),
                int(data.get("persen", 60)),
                int(data.get("transport_riil", 0)),
                int(data.get("uang_rapat", 0)),
                data.get("kegiatan", "").strip(),
                data.get("narasi_biaya", "").strip(),
                data.get("hasil_laporan", "").strip(),
                data.get("status", "Draft"),
                json.dumps(data.get("peserta", [])),
                trip_id,
            ),
        )
        conn.commit()
        conn.close()
        return self.send_json({"ok": True})

    def handle_create_employee(self):
        data = self.read_json_body()
        conn = get_db()
        conn.execute(
            "INSERT OR REPLACE INTO employees (nama, nip, gol, jabatan_st, jabatan_sppd) VALUES (?, ?, ?, ?, ?)",
            (
                data.get("nama", "").strip(),
                data.get("nip", "").strip(),
                data.get("gol", "").strip(),
                data.get("jabatan_st", "-").strip(),
                data.get("jabatan_sppd", "Staf Dit Pengelolaan B3").strip(),
            ),
        )
        conn.commit()
        conn.close()
        return self.send_json({"ok": True}, status=201)

    def handle_update_sbu(self, sbu_id: int):
        data = self.read_json_body()
        conn = get_db()
        conn.execute(
            "UPDATE sbu_rates SET luar_kota=?, dalam_kota=?, diklat=? WHERE id=?",
            (int(data["luar_kota"]), int(data["dalam_kota"]), int(data["diklat"]), sbu_id),
        )
        conn.commit()
        conn.close()
        return self.send_json({"ok": True})

    def handle_save_settings(self):
        data = self.read_json_body()
        conn = get_db()
        for k, v in data.items():
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (str(k), str(v)))
        conn.commit()
        conn.close()
        return self.send_json({"ok": True})

    def handle_upload_photo(self, trip_id: int):
        data = self.read_json_body()
        fname = safe_slug(data.get("filename", "foto")) + ".jpg"
        b64 = data.get("data_url", "")
        if "," in b64:
            b64 = b64.split(",", 1)[1]
        raw = base64.b64decode(b64)
        tdir = os.path.join(UPLOAD_DIR, f"trip_{trip_id}")
        os.makedirs(tdir, exist_ok=True)
        fpath = os.path.join(tdir, f"{len(os.listdir(tdir))+1:02d}_{fname}")
        with open(fpath, "wb") as f:
            f.write(raw)
        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO trip_photos (trip_id, filename, filepath) VALUES (?, ?, ?)", (trip_id, fname, fpath))
        pid = cur.lastrowid
        conn.commit()
        conn.close()
        return self.send_json({"id": pid, "filename": fname, "ok": True}, status=201)

    def handle_generate(self, trip_id: int, module: str, qs: dict):
        conn = get_db()
        row = conn.execute("SELECT * FROM trips WHERE id=?", (trip_id,)).fetchone()
        if not row:
            conn.close()
            return self.send_error(HTTPStatus.NOT_FOUND, "Trip not found")
        trip = dict(row)
        peserta_names = json.loads(trip["peserta_json"] or "[]")
        participants = resolve_participants(conn, peserta_names)
        settings = fetch_settings(conn)
        photos = [r["filepath"] for r in conn.execute("SELECT filepath FROM trip_photos WHERE trip_id=? ORDER BY id", (trip_id,)).fetchall()]
        conn.close()

        slug = safe_slug(f"{trip['no_st']}_{trip['perusahaan']}")
        crop_gps = qs.get("crop_gps", ["0"])[0] == "1"
        inline_pdf = qs.get("download", ["0"])[0] != "1"

        if module == "rincian":
            out = os.path.join(OUTPUT_DIR, f"Rincian_Biaya_{slug}.pdf")
            build_rincian_pdf(trip, participants, settings, out)
            return self.send_file(out, os.path.basename(out), inline=inline_pdf)
        if module == "sppd-depan":
            out = os.path.join(OUTPUT_DIR, f"SPPD_Depan_{slug}.pdf")
            build_sppd_depan_pdf(trip, participants, settings, out)
            return self.send_file(out, os.path.basename(out), inline=inline_pdf)
        if module == "dprill":
            out = os.path.join(OUTPUT_DIR, f"DPRill_{slug}.pdf")
            build_dprill_pdf(trip, participants, settings, out)
            return self.send_file(out, os.path.basename(out), inline=inline_pdf)
        if module == "nominatif-pdf":
            out = os.path.join(OUTPUT_DIR, f"Nominatif_{slug}.pdf")
            build_nominatif_pdf(trip, participants, settings, out)
            return self.send_file(out, os.path.basename(out), inline=inline_pdf)
        if module == "nominatif-xlsx":
            out = os.path.join(OUTPUT_DIR, f"Nominatif_{slug}.xlsx")
            build_nominatif_xlsx(trip, participants, settings, out)
            return self.send_file(out, os.path.basename(out), inline=False)
        if module == "laporan":
            out = os.path.join(OUTPUT_DIR, f"Laporan_{slug}.pdf")
            build_laporan_pdf(trip, participants, settings, photos, out, crop_gps=crop_gps)
            return self.send_file(out, os.path.basename(out), inline=inline_pdf)

        return self.send_error(HTTPStatus.BAD_REQUEST, "Unknown module")


def main():
    init_db()
    host = os.environ.get("SPJ_HOST", "0.0.0.0")
    port = int(os.environ.get("SPJ_PORT", "8000"))
    lan_ip = get_lan_ip()
    httpd = ThreadingHTTPServer((host, port), SPJHandler)
    print(f"======================================================")
    print(f"  SPJ & SPPD PB3 Dashboard Running!")
    print(f"  Lokal  : http://localhost:{port}")
    print(f"  WiFi   : http://{lan_ip}:{port}")
    print(f"======================================================", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")


if __name__ == "__main__":
    main()
