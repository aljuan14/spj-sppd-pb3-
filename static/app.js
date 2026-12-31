const state = {
  overview: null,
  trips: [],
  employees: [],
  sbu: [],
  settings: {},
  pickedPeserta: [],
  activePhotoTripId: null,
};

const fmtRp = (n) => "Rp " + Number(n || 0).toLocaleString("id-ID");
const fmtShortRp = (n) => {
  n = Number(n || 0);
  if (n >= 1000000) return "Rp " + (n / 1000000).toFixed(1) + " jt";
  if (n >= 1000) return "Rp " + Math.round(n / 1000) + " rb";
  return "Rp " + n;
};

function showToast(msg) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.classList.add("show");
  setTimeout(() => t.classList.remove("show"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// Navigation
function switchView(viewId) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  const target = document.getElementById("view-" + viewId);
  if (target) target.classList.add("active");

  document.querySelectorAll("[data-view]").forEach(b => {
    b.classList.toggle("active", b.dataset.view === viewId);
  });
}

document.querySelectorAll("[data-view]").forEach(btn => {
  btn.addEventListener("click", () => switchView(btn.dataset.view));
});
document.querySelectorAll("[data-goto]").forEach(btn => {
  btn.addEventListener("click", () => switchView(btn.dataset.goto));
});

// Load all data
async function loadAll() {
  const [overview, trips, employees, sbu, settings] = await Promise.all([
    api("/api/overview"),
    api("/api/trips"),
    api("/api/employees"),
    api("/api/sbu"),
    api("/api/settings"),
  ]);
  state.overview = overview;
  state.trips = trips;
  state.employees = employees;
  state.sbu = sbu;
  state.settings = settings;

  renderOverview();
  renderTrips();
  renderEmployees();
  renderSbu();
  renderSettings();
}

// RENDER OVERVIEW
function renderOverview() {
  const ov = state.overview;
  document.getElementById("lanUrlText").textContent = ov.lan_url.replace("http://", "");
  document.getElementById("settingsLanUrl").textContent = ov.lan_url;
  document.getElementById("notifBadge").textContent = ov.total_st;

  // Donuts
  const circ = 2 * Math.PI * 38;
  document.getElementById("donutVal1").textContent = ov.completion_pct + "%";
  document.getElementById("donutRing1").style.strokeDashoffset = circ * (1 - ov.completion_pct / 100);

  const sppdPct = Math.min(100, Math.round((ov.total_sppd / 35) * 100));
  document.getElementById("donutVal2").textContent = ov.total_sppd;
  document.getElementById("donutRing2").style.strokeDashoffset = circ * (1 - sppdPct / 100);

  // Capsule bars
  const caps = [
    { val: ov.total_st, pct: Math.min(95, ov.total_st * 10), cls: "cyan" },
    { val: ov.total_sppd, pct: Math.min(95, ov.total_sppd * 3), cls: "orange" },
    { val: ov.emp_count, pct: Math.min(95, ov.emp_count * 6), cls: "cyan" },
  ];
  document.getElementById("capsuleBars").innerHTML = caps.map(c => `
    <div class="cap-col">
      <div class="cap-val">${c.val}</div>
      <div class="cap-shell"><div class="cap-fill ${c.cls}" style="height:${c.pct}%"></div></div>
    </div>
  `).join("");
  document.getElementById("legEmp").textContent = `${ov.emp_count} Pegawai Terdaftar`;
  document.getElementById("legSbu").textContent = `${ov.sbu_count} Provinsi SBU`;

  // KPIs
  document.getElementById("kpiSt").textContent = ov.total_st;
  document.getElementById("kpiSppd").textContent = ov.total_sppd;
  document.getElementById("kpiBudgetShort").textContent = fmtShortRp(ov.total_budget);
  document.getElementById("kpiDone").textContent = ov.completion_pct + "%";

  // Recent list
  const recent = state.trips.slice(0, 3);
  document.getElementById("recentList").innerHTML = recent.map(t => `
    <div class="recent-item">
      <div>
        <div class="ri-title">${t.perusahaan}</div>
        <div class="ri-sub">${t.no_st} · ${t.peserta.length} org · ${fmtRp(t.total_biaya)}</div>
      </div>
      <button class="gen-btn" onclick="switchView('trips')">Buka</button>
    </div>
  `).join("");

  // Grouped bars (participants per ST)
  const series = ov.trip_series || [];
  const maxP = Math.max(5, ...series.map(s => s.peserta));
  document.getElementById("groupedBars").innerHTML = series.slice(0, 6).map((s, i) => {
    const h = Math.max(16, Math.round((s.peserta / maxP) * 82));
    return `
      <div class="gb-item">
        <div class="gb-bar c${i % 3}" style="height:${h}px" title="${s.label}: ${s.peserta} org"></div>
        <div class="gb-lbl">${s.label}</div>
      </div>
    `;
  }).join("");

  // Neon Pink Area Chart (budget per ST)
  const svg = document.getElementById("areaChart");
  if (series.length) {
    const maxB = Math.max(1, ...series.map(s => s.total));
    const W = 360, H = 140, padX = 16, padY = 26;
    const pts = series.map((s, i) => {
      const x = padX + (i / Math.max(1, series.length - 1)) * (W - 2 * padX);
      const y = H - 14 - (s.total / maxB) * (H - padY - 22);
      return { x, y, val: s.total, lbl: s.label };
    });
    const lineD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
    const areaD = `${lineD} L${pts[pts.length - 1].x.toFixed(1)},${H - 10} L${pts[0].x.toFixed(1)},${H - 10} Z`;
    const hi = pts.reduce((a, b) => (b.val > a.val ? b : a), pts[0]);
    svg.innerHTML = `
      <defs>
        <linearGradient id="areaPink" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#ff1b6b" stop-opacity="0.55"/>
          <stop offset="100%" stop-color="#ff1b6b" stop-opacity="0.02"/>
        </linearGradient>
      </defs>
      <path d="${areaD}" fill="url(#areaPink)"/>
      <path d="${lineD}" fill="none" stroke="#ff2e7a" stroke-width="2.2"/>
      ${pts.map(p => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.5" fill="#fff" stroke="#ff1b6b" stroke-width="2"/>`).join("")}
      <rect x="${Math.max(4, hi.x - 36).toFixed(1)}" y="${Math.max(2, hi.y - 24).toFixed(1)}" width="72" height="18" rx="6" fill="#ff1b6b"/>
      <text x="${Math.max(40, hi.x).toFixed(1)}" y="${Math.max(14, hi.y - 12).toFixed(1)}" text-anchor="middle" fill="#fff" font-size="9.5" font-weight="700">${fmtShortRp(hi.val)}</text>
    `;
  }

  // Dual Wave Chart (by province)
  const provEntries = Object.entries(ov.by_prov || {});
  const wSvg = document.getElementById("waveChart");
  wSvg.innerHTML = `
    <path d="M10,95 C60,20 110,115 160,55 C210,15 260,95 310,45" fill="none" stroke="#ff2e7a" stroke-width="2.4"/>
    <path d="M10,70 C70,115 120,30 175,80 C225,115 265,25 310,65" fill="none" stroke="#00e5ff" stroke-width="2.2"/>
    <circle cx="85" cy="64" r="4" fill="#fff"/>
    <circle cx="175" cy="68" r="4" fill="#fff"/>
    <circle cx="255" cy="56" r="4" fill="#fff"/>
  `;
  document.getElementById("waveLabels").innerHTML = provEntries.slice(0, 3).map(([k, v]) => `<span>${k}: ${fmtShortRp(v)}</span>`).join("");
}

// RENDER TRIPS
function renderTrips() {
  const q = (document.getElementById("tripSearch").value || "").toLowerCase();
  const filtered = state.trips.filter(t =>
    t.no_st.toLowerCase().includes(q) ||
    t.perusahaan.toLowerCase().includes(q) ||
    t.kota.toLowerCase().includes(q)
  );
  const el = document.getElementById("tripsContainer");
  el.innerHTML = filtered.map(t => {
    const stCls = (t.status || "Draft").toLowerCase();
    return `
      <div class="neo-card trip-card">
        <div class="tc-top">
          <div>
            <div class="tc-no">${t.no_st}</div>
            <div class="tc-title">${t.perusahaan}</div>
          </div>
          <span class="status-badge ${stCls}">${t.status}</span>
        </div>
        <div class="tc-meta">
          <span>📍 ${t.kota}, ${t.provinsi}</span>
          <span>📅 ${t.tgl_berangkat} (${t.hari} hr)</span>
          <span>💰 ${fmtRp(t.total_biaya)}</span>
        </div>
        <div class="tc-peserta">
          ${t.peserta.map((p, i) => `<span class="p-tag">${i + 1}. ${p}</span>`).join("")}
        </div>
        <div class="tc-actions">
          <button class="gen-btn" onclick="openPdfPreview('/api/trips/${t.id}/generate/rincian', 'Rincian Biaya — ${t.perusahaan.replace(/'/g, "\\'")}')">👁️ Rincian PDF</button>
          <button class="gen-btn" onclick="openPdfPreview('/api/trips/${t.id}/generate/sppd-depan', 'SPPD Depan — ${t.perusahaan.replace(/'/g, "\\'")}')">👁️ SPPD Depan</button>
          <button class="gen-btn purple" onclick="openPdfPreview('/api/trips/${t.id}/generate/nominatif-pdf', 'Daftar Nominatif — ${t.perusahaan.replace(/'/g, "\\'")}')">👁️ Nominatif PDF</button>
          <a class="gen-btn purple" href="/api/trips/${t.id}/generate/nominatif-xlsx?download=1">⬇️ Nominatif XLSX</a>
          <button class="gen-btn" onclick="openPdfPreview('/api/trips/${t.id}/generate/dprill', 'DPRill — ${t.perusahaan.replace(/'/g, "\\'")}')">👁️ DPRill</button>
          <button class="gen-btn pink" onclick="openPhotoModal(${t.id})">👁️ Laporan &amp; Foto (${t.photo_count})</button>
          <button class="pill-dark" style="padding:4px 10px; font-size:11px;" onclick="editTrip(${t.id})">Edit</button>
          <button class="del-x" onclick="deleteTrip(${t.id})">Hapus</button>
        </div>
      </div>
    `;
  }).join("");
}

// RENDER MASTER EMPLOYEES
function renderEmployees() {
  const tbody = document.getElementById("empTableBody");
  tbody.innerHTML = state.employees.map(e => `
    <tr>
      <td><strong>${e.nama}</strong></td>
      <td>${e.nip || "-"}</td>
      <td>${e.gol || "-"}</td>
      <td>${e.jabatan_sppd || "-"}</td>
      <td><button class="del-x" onclick="deleteEmployee(${e.id})">✕</button></td>
    </tr>
  `).join("");
}

// RENDER SBU TABLE
function renderSbu() {
  const q = (document.getElementById("sbuSearch").value || "").toLowerCase();
  const list = state.sbu.filter(s => s.provinsi.toLowerCase().includes(q));
  document.getElementById("sbuTableBody").innerHTML = list.map(s => `
    <tr>
      <td><strong>${s.provinsi}</strong></td>
      <td>${fmtRp(s.luar_kota)}</td>
      <td>${fmtRp(s.dalam_kota)}</td>
      <td>${fmtRp(s.diklat)}</td>
    </tr>
  `).join("");

  const sel = document.getElementById("fProvinsi");
  if (sel && sel.options.length === 0) {
    sel.innerHTML = state.sbu.map(s => `<option value="${s.provinsi}">${s.provinsi}</option>`).join("");
  }
}

// RENDER SETTINGS
function renderSettings() {
  const form = document.getElementById("settingsForm");
  Object.entries(state.settings).forEach(([k, v]) => {
    const inp = form.elements[k];
    if (inp) inp.value = v;
  });
}

// TRIP MODAL LOGIC
function renderPesertaPicker() {
  const el = document.getElementById("pesertaPicker");
  el.innerHTML = state.employees.map(e => {
    const idx = state.pickedPeserta.indexOf(e.nama);
    const picked = idx >= 0;
    return `<button type="button" class="chip-btn ${picked ? "picked" : ""}" onclick="togglePeserta('${e.nama.replace(/'/g, "\\'")}')">${picked ? (idx + 1) + ". " : "+ "}${e.nama}</button>`;
  }).join("");
}

window.togglePeserta = (nama) => {
  const idx = state.pickedPeserta.indexOf(nama);
  if (idx >= 0) state.pickedPeserta.splice(idx, 1);
  else state.pickedPeserta.push(nama);
  renderPesertaPicker();
};

function syncTarifFromProv() {
  const prov = document.getElementById("fProvinsi").value;
  const mode = document.getElementById("fModeTarif").value;
  const row = state.sbu.find(s => s.provinsi === prov);
  if (!row) return;
  if (mode === "luar_kota") {
    document.getElementById("fTarif").value = row.luar_kota;
    document.getElementById("fPersen").value = 60;
    document.getElementById("fNarasiBiaya").value = `Uang Harian Perjadin ${prov}`;
  } else if (mode === "dalam_kota") {
    document.getElementById("fTarif").value = row.dalam_kota;
    document.getElementById("fPersen").value = 60;
    document.getElementById("fNarasiBiaya").value = `Uang Harian Perjadin ${prov}`;
  } else {
    document.getElementById("fPersen").value = 100;
  }
}

function openTripModal(trip = null) {
  document.getElementById("modalTitle").textContent = trip ? "Edit Surat Tugas" : "Tambah Surat Tugas Baru";
  document.getElementById("fTripId").value = trip ? trip.id : "";
  document.getElementById("fNoSt").value = trip ? trip.no_st : "";
  document.getElementById("fTglSt").value = trip ? trip.tgl_st : "31 Desember 2026";
  document.getElementById("fPerusahaan").value = trip ? trip.perusahaan : "";
  document.getElementById("fKota").value = trip ? trip.kota : "";
  document.getElementById("fTglBerangkat").value = trip ? trip.tgl_berangkat : "";
  document.getElementById("fTglPulang").value = trip ? trip.tgl_pulang : "";
  document.getElementById("fProvinsi").value = trip ? trip.provinsi : "Jawa Barat";
  document.getElementById("fModeTarif").value = trip ? trip.mode_tarif : "luar_kota";
  document.getElementById("fHari").value = trip ? trip.hari : 1;
  document.getElementById("fTarif").value = trip ? trip.tarif : 430000;
  document.getElementById("fPersen").value = trip ? trip.persen : 60;
  document.getElementById("fStatus").value = trip ? trip.status : "Draft";
  document.getElementById("fUangRapat").value = trip ? trip.uang_rapat : 0;
  document.getElementById("fTransportRiil").value = trip ? trip.transport_riil : 0;
  document.getElementById("fNarasiBiaya").value = trip ? trip.narasi_biaya : "Uang Harian Perjadin Jawa Barat";
  document.getElementById("fKegiatan").value = trip ? trip.kegiatan : "";
  document.getElementById("fHasilLaporan").value = trip ? (trip.hasil_laporan || "") : "";
  state.pickedPeserta = trip ? [...trip.peserta] : [];
  renderPesertaPicker();
  document.getElementById("tripModal").classList.add("open");
}

window.editTrip = (id) => {
  const t = state.trips.find(x => x.id === id);
  if (t) openTripModal(t);
};

window.deleteTrip = async (id) => {
  if (!confirm("Hapus Surat Tugas ini?")) return;
  await api(`/api/trips/${id}`, { method: "DELETE" });
  showToast("Surat Tugas dihapus");
  loadAll();
};

window.deleteEmployee = async (id) => {
  await api(`/api/employees/${id}`, { method: "DELETE" });
  showToast("Pegawai dihapus");
  loadAll();
};

// PHOTO MODAL
window.openPhotoModal = async (tripId) => {
  state.activePhotoTripId = tripId;
  const t = state.trips.find(x => x.id === tripId);
  document.getElementById("photoModalTitle").textContent = `Dokumentasi — ${t ? t.perusahaan : ""}`;
  await refreshPhotoList();
  document.getElementById("photoModal").classList.add("open");
};

async function refreshPhotoList() {
  const photos = await api(`/api/trips/${state.activePhotoTripId}/photos`);
  const el = document.getElementById("photoList");
  el.innerHTML = photos.length
    ? photos.map(p => `<div class="photo-row"><span>📷 ${p.filename}</span><button class="del-x" onclick="deletePhoto(${p.id})">Hapus</button></div>`).join("")
    : `<div class="muted">Belum ada foto diupload (tetap bisa download Laporan tanpa foto).</div>`;
}

window.deletePhoto = async (pid) => {
  await api(`/api/photos/${pid}`, { method: "DELETE" });
  await refreshPhotoList();
  loadAll();
};

document.getElementById("photoFileInput").addEventListener("change", async (e) => {
  const files = Array.from(e.target.files || []);
  for (const file of files) {
    const dataUrl = await new Promise((resolve) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.readAsDataURL(file);
    });
    await api(`/api/trips/${state.activePhotoTripId}/photos`, {
      method: "POST",
      body: JSON.stringify({ filename: file.name, data_url: dataUrl }),
    });
  }
  e.target.value = "";
  showToast(`${files.length} foto berhasil diupload`);
  await refreshPhotoList();
  loadAll();
});

// PDF PREVIEW MODAL
window.openPdfPreview = (url, title) => {
  const sep = url.includes("?") ? "&" : "?";
  const previewUrl = `${url}${sep}t=${Date.now()}`;
  const downloadUrl = `${url}${sep}download=1`;
  document.getElementById("previewTitle").textContent = title || "Preview Dokumen PDF";
  document.getElementById("previewFrame").src = previewUrl;
  document.getElementById("btnPreviewNewTab").href = previewUrl;
  document.getElementById("btnPreviewDownload").href = downloadUrl;
  document.getElementById("previewModal").classList.add("open");
};

document.getElementById("btnClosePreview").onclick = () => {
  document.getElementById("previewModal").classList.remove("open");
  document.getElementById("previewFrame").src = "about:blank";
};

document.getElementById("btnDownloadLaporanNow").addEventListener("click", () => {
  const crop = document.getElementById("chkCropGps").checked ? "1" : "0";
  const t = state.trips.find(x => x.id === state.activePhotoTripId);
  document.getElementById("photoModal").classList.remove("open");
  openPdfPreview(
    `/api/trips/${state.activePhotoTripId}/generate/laporan?crop_gps=${crop}`,
    `Laporan Perjalanan Dinas — ${t ? t.perusahaan : ""}`
  );
});
document.getElementById("btnClosePhoto").onclick = () => document.getElementById("photoModal").classList.remove("open");
document.getElementById("btnDonePhoto").onclick = () => document.getElementById("photoModal").classList.remove("open");

// Event listeners
document.getElementById("btnAddTrip").onclick = () => openTripModal(null);
document.getElementById("btnQuickNewTrip").onclick = () => { switchView("trips"); openTripModal(null); };
document.getElementById("btnCloseModal").onclick = () => document.getElementById("tripModal").classList.remove("open");
document.getElementById("btnCancelModal").onclick = () => document.getElementById("tripModal").classList.remove("open");
document.getElementById("fProvinsi").addEventListener("change", syncTarifFromProv);
document.getElementById("fModeTarif").addEventListener("change", syncTarifFromProv);
document.getElementById("tripSearch").addEventListener("input", renderTrips);
document.getElementById("sbuSearch").addEventListener("input", renderSbu);

document.getElementById("tripForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = document.getElementById("fTripId").value;
  const payload = {
    no_st: document.getElementById("fNoSt").value,
    tgl_st: document.getElementById("fTglSt").value,
    perusahaan: document.getElementById("fPerusahaan").value,
    kota: document.getElementById("fKota").value,
    tgl_berangkat: document.getElementById("fTglBerangkat").value,
    tgl_pulang: document.getElementById("fTglPulang").value,
    provinsi: document.getElementById("fProvinsi").value,
    mode_tarif: document.getElementById("fModeTarif").value,
    hari: parseInt(document.getElementById("fHari").value, 10) || 1,
    tarif: parseInt(document.getElementById("fTarif").value, 10) || 0,
    persen: parseInt(document.getElementById("fPersen").value, 10) || 60,
    status: document.getElementById("fStatus").value,
    uang_rapat: parseInt(document.getElementById("fUangRapat").value, 10) || 0,
    transport_riil: parseInt(document.getElementById("fTransportRiil").value, 10) || 0,
    narasi_biaya: document.getElementById("fNarasiBiaya").value,
    kegiatan: document.getElementById("fKegiatan").value,
    hasil_laporan: document.getElementById("fHasilLaporan").value,
    peserta: state.pickedPeserta,
  };
  if (id) {
    await api(`/api/trips/${id}`, { method: "PUT", body: JSON.stringify(payload) });
    showToast("Surat Tugas diperbarui!");
  } else {
    await api("/api/trips", { method: "POST", body: JSON.stringify(payload) });
    showToast("Surat Tugas baru disimpan!");
  }
  document.getElementById("tripModal").classList.remove("open");
  loadAll();
});

document.getElementById("empForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await api("/api/employees", {
    method: "POST",
    body: JSON.stringify({
      nama: document.getElementById("empNama").value,
      nip: document.getElementById("empNip").value,
      gol: document.getElementById("empGol").value,
      jabatan_sppd: document.getElementById("empJab").value || "Staf Dit Pengelolaan B3",
    }),
  });
  e.target.reset();
  showToast("Pegawai ditambahkan!");
  loadAll();
});

document.getElementById("settingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {};
  Array.from(e.target.elements).forEach(el => {
    if (el.name) payload[el.name] = el.value;
  });
  await api("/api/settings", { method: "POST", body: JSON.stringify(payload) });
  showToast("Pengaturan tersimpan!");
  loadAll();
});

function copyLan() {
  if (!state.overview) return;
  navigator.clipboard?.writeText(state.overview.lan_url);
  showToast("Alamat WiFi disalin: " + state.overview.lan_url);
}
document.getElementById("lanPill").onclick = copyLan;
document.getElementById("btnCopyLan").onclick = copyLan;

// Theme toggle (Light mode default!)
const btnTheme = document.getElementById("btnTheme");
function applyTheme(mode) {
  document.body.classList.toggle("dark", mode === "dark");
  btnTheme.textContent = mode === "dark" ? "☀️" : "🌙";
  localStorage.setItem("spj_theme", mode);
}
applyTheme(localStorage.getItem("spj_theme") || "light");
btnTheme.onclick = () => applyTheme(document.body.classList.contains("dark") ? "light" : "dark");

loadAll();
