import React, { useEffect, useMemo, useRef, useState } from 'react'
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Download,
  Droplets,
  Edit3,
  Eye,
  FileSpreadsheet,
  Filter,
  Info,
  Layers,
  MapPin,
  Moon,
  Plus,
  Printer,
  RotateCcw,
  Search,
  SlidersHorizontal,
  Sun,
  ThermometerSun,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import initialCorridors from './data/corridors.json'

const STORAGE_KEY = 'teduh_flow_corridors_v1'

const TYPOLOGY_SPEC = {
  'Tipe A': { width: 1.8, capex: 275, opex: 18, bgShare: 0.4, albedo: '0,35-0,45', desc: 'Trotoar sempit (1,5-2,0 m): PICP beralbedo tinggi + rambatan vertikal + jalur bebas >= 1,5 m.' },
  'Tipe B': { width: 2.8, capex: 395, opex: 24, bgShare: 0.65, albedo: '0,40-0,50', desc: 'Trotoar sedang (2,0-3,5 m): PICP 1,8 m + bioswale modular 1,0 m + pohon Tanjung + underdrain.' },
  'Tipe C': { width: 4.0, capex: 560, opex: 32, bgShare: 0.75, albedo: '0,45-0,55', desc: 'Koridor lebar/plaza (> 3,5 m): Cool permeable pavement + rain garden bertingkat + kanopi lebar.' },
}

const SCHEMES = {
  S1: { id: 'S1', name: 'Rancangan Utama (35/35/30)', wh: 0.35, wf: 0.35, wt: 0.30 },
  S2: { id: 'S2', name: 'Bobot Merata (33/33/34)', wh: 1 / 3, wf: 1 / 3, wt: 1 / 3 },
  S3: { id: 'S3', name: 'Dominan Genangan (20/60/20)', wh: 0.20, wf: 0.60, wt: 0.20 },
}

function recalcCorridor(item) {
  const spec = TYPOLOGY_SPEC[item.tipologi] || TYPOLOGY_SPEC['Tipe B']
  const units = Math.max(1, Math.min(10, Number(item.units_100m) || 1))
  const area_m2 = +(units * 100 * spec.width).toFixed(1)
  const area_ha = area_m2 / 10000
  const dq = +(0.00278 * (0.90 - 0.35) * 100 * area_ha * 1000).toFixed(2)
  const v_full = +(area_m2 * 0.30 * 0.35).toFixed(2)
  const v_eff = +(v_full * spec.bgShare).toFixed(2)
  const capex = +(units * spec.capex).toFixed(1)
  const opex = +(units * spec.opex).toFixed(1)
  const tco10 = +(capex + 10 * opex).toFixed(1)
  const h = Math.max(0, Math.min(1, Number(item.heat_proxy_score) || 0.5))
  const f = Math.max(0, Math.min(1, Number(item.flood_proxy_score) || 0.5))
  const t = Math.max(0, Math.min(1, Number(item.transit_access_score) || 0.5))
  const score = +((0.35 * h + 0.35 * f + 0.30 * t) * 100).toFixed(2)
  return {
    ...item,
    units_100m: units,
    modular_length_m: units * 100,
    area_m2,
    delta_q_ls: dq,
    v_pori_full_m3: v_full,
    v_pori_eff_m3: v_eff,
    capex_jt: capex,
    opex_yr_jt: opex,
    tco_10yr_jt: tco10,
    heat_proxy_score: h,
    flood_proxy_score: f,
    transit_access_score: t,
    teduh_score_100: score,
  }
}

function solveKnapsackDP(items, budgetJt, scheme) {
  const step = 5 // 5 jt IDR unit for exact 0/1 knapsack in browser
  const cap = Math.floor(budgetJt / step)
  const n = items.length
  const scored = items.map((it) => {
    const p = scheme.wh * it.heat_proxy_score + scheme.wf * it.flood_proxy_score + scheme.wt * it.transit_access_score
    return { ...it, activeScore: p, impact: p * it.delta_q_ls, w: Math.max(1, Math.round(it.capex_jt / step)) }
  })

  // DP table for exact optimal 0/1 selection
  const dp = new Float64Array(cap + 1)
  const keep = Array.from({ length: n }, () => new Uint8Array(cap + 1))

  for (let i = 0; i < n; i++) {
    const wi = scored[i].w
    const vi = scored[i].impact
    for (let c = cap; c >= wi; c--) {
      const cand = dp[c - wi] + vi
      if (cand > dp[c] + 1e-9) {
        dp[c] = cand
        keep[i][c] = 1
      }
    }
  }

  const chosen = []
  let c = cap
  for (let i = n - 1; i >= 0; i--) {
    if (c >= scored[i].w && keep[i][c] === 1) {
      chosen.push(scored[i])
      c -= scored[i].w
    }
  }
  return chosen.sort((a, b) => b.activeScore - a.activeScore)
}

function solveProtocolBaseline(items, budgetJt, scheme) {
  const scored = items.map((it) => {
    const p = scheme.wh * it.heat_proxy_score + scheme.wf * it.flood_proxy_score + scheme.wt * it.transit_access_score
    return { ...it, activeScore: p, impact: p * it.delta_q_ls }
  })
  // Match Python baseline_protokol exactly: widest/longest arterial corridors first without dual risk scoring
  const ordered = [...scored].sort(
    (a, b) =>
      (b.units_100m - a.units_100m) ||
      (b.capex_jt - a.capex_jt) ||
      ((b.osm_length_m || 0) - (a.osm_length_m || 0))
  )
  const chosen = []
  let spent = 0
  for (const it of ordered) {
    if (spent + it.capex_jt <= budgetJt) {
      chosen.push(it)
      spent += it.capex_jt
    }
  }
  return chosen
}

export default function App() {
  const [dark, setDark] = useState(false)
  const [page, setPage] = useState('overview')
  const [corridors, setCorridors] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY)
      if (saved) {
        const parsed = JSON.parse(saved)
        if (Array.isArray(parsed) && parsed.length > 0) return parsed
      }
    } catch {}
    return initialCorridors
  })
  const [search, setSearch] = useState('')
  const [hubFilter, setHubFilter] = useState('ALL')
  const [typeFilter, setTypeFilter] = useState('ALL')
  const [budgetMiliar, setBudgetMiliar] = useState(10)
  const [schemeId, setSchemeId] = useState('S1')
  const [modalMode, setModalMode] = useState(null) // 'create' | 'edit' | 'detail'
  const [activeItem, setActiveItem] = useState(null)
  const [toast, setToast] = useState(null)
  const fileInputRef = useRef(null)

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
  }, [dark])

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(corridors))
    } catch {}
  }, [corridors])

  const notify = (msg) => {
    setToast(msg)
    setTimeout(() => setToast(null), 3200)
  }

  const activeScheme = SCHEMES[schemeId]

  const optResult = useMemo(() => {
    const budgetJt = budgetMiliar * 1000
    const milpSel = solveKnapsackDP(corridors, budgetJt, activeScheme)
    const baseSel = solveProtocolBaseline(corridors, budgetJt, activeScheme)
    const sum = (arr) => ({
      n: arr.length,
      len: arr.reduce((a, b) => a + b.modular_length_m, 0),
      capex: arr.reduce((a, b) => a + b.capex_jt, 0),
      opex: arr.reduce((a, b) => a + b.opex_yr_jt, 0),
      tco10: arr.reduce((a, b) => a + b.tco_10yr_jt, 0),
      dq: arr.reduce((a, b) => a + b.delta_q_ls, 0),
      vEff: arr.reduce((a, b) => a + b.v_pori_eff_m3, 0),
      impact: arr.reduce((a, b) => a + b.impact, 0),
      meanRisk: arr.length ? (arr.reduce((a, b) => a + b.activeScore * 100, 0) / arr.length) : 0,
    })
    const m = sum(milpSel)
    const b = sum(baseSel)
    const gainPct = b.impact > 0 ? ((m.impact - b.impact) / b.impact) * 100 : 0
    return { milpSel, baseSel, m, b, gainPct }
  }, [corridors, budgetMiliar, activeScheme])

  const liveKPI = useMemo(() => {
    const totalDQ = corridors.reduce((a, b) => a + b.delta_q_ls, 0)
    const totalV = corridors.reduce((a, b) => a + b.v_pori_eff_m3, 0)
    const totalLenKm = corridors.reduce((a, b) => a + b.modular_length_m, 0) / 1000
    return { count: corridors.length, totalDQ, totalV, totalLenKm }
  }, [corridors])

  const filtered = useMemo(() => {
    return corridors.filter((c) => {
      if (hubFilter !== 'ALL' && c.hub_id !== hubFilter) return false
      if (typeFilter !== 'ALL' && c.tipologi !== typeFilter) return false
      if (search.trim()) {
        const q = search.toLowerCase()
        return (
          c.street_name.toLowerCase().includes(q) ||
          c.hub_name.toLowerCase().includes(q) ||
          c.seg_id.toLowerCase().includes(q)
        )
      }
      return true
    })
  }, [corridors, hubFilter, typeFilter, search])

  const handleSaveItem = (formVal) => {
    const computed = recalcCorridor(formVal)
    if (modalMode === 'create') {
      setCorridors((prev) => [computed, ...prev])
      notify(`Koridor "${computed.street_name}" ditambahkan dan disinkronkan ke seluruh analitik.`)
    } else {
      setCorridors((prev) => prev.map((c) => (c.seg_id === computed.seg_id ? computed : c)))
      notify(`Perubahan koridor "${computed.street_name}" berhasil disimpan.`)
    }
    setModalMode(null)
    setActiveItem(null)
  }

  const handleDelete = (segId, name) => {
    setCorridors((prev) => prev.filter((c) => c.seg_id !== segId))
    notify(`Koridor "${name}" dihapus dari daftar audit.`)
  }

  const handleReset = () => {
    setCorridors(initialCorridors)
    notify('Data dikembalikan ke 60 koridor nyata zona transit Jakarta (OSM + SRTM + NASA POWER).')
  }

  const handleUploadFile = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = (ev) => {
      try {
        const text = String(ev.target?.result || '')
        let added = []
        if (file.name.toLowerCase().endsWith('.json')) {
          const parsed = JSON.parse(text)
          const arr = Array.isArray(parsed) ? parsed : [parsed]
          added = arr.map((r, i) =>
            recalcCorridor({
              seg_id: r.seg_id || `UPL-${Date.now()}-${i}`,
              hub_id: r.hub_id || 'TNA',
              hub_name: r.hub_name || 'Stasiun Tanah Abang',
              city: r.city || 'Jakarta Pusat',
              street_name: r.street_name || `Koridor Unggahan #${i + 1}`,
              tipologi: r.tipologi || 'Tipe B',
              units_100m: Number(r.units_100m) || 2,
              elevation_m: Number(r.elevation_m) || 8,
              dist_transit_m: Number(r.dist_transit_m) || 120,
              bldg_count_100m: Number(r.bldg_count_100m) || 110,
              green_count_100m: Number(r.green_count_100m) || 0,
              heat_proxy_score: Number(r.heat_proxy_score) || 0.72,
              flood_proxy_score: Number(r.flood_proxy_score) || 0.68,
              transit_access_score: Number(r.transit_access_score) || 0.80,
            })
          )
        } else {
          const lines = text.split(/\r?\n/).filter((l) => l.trim())
          const headers = lines[0].split(',').map((h) => h.trim())
          added = lines.slice(1).map((ln, i) => {
            const cols = ln.split(',').map((v) => v.trim())
            const row = Object.fromEntries(headers.map((h, idx) => [h, cols[idx]]))
            return recalcCorridor({
              seg_id: row.seg_id || `CSV-${Date.now()}-${i}`,
              hub_id: row.hub_id || 'TNA',
              hub_name: row.hub_name || 'Zona Transit Jakarta',
              city: row.city || 'DKI Jakarta',
              street_name: row.street_name || `Koridor CSV #${i + 1}`,
              tipologi: TYPOLOGY_SPEC[row.tipologi] ? row.tipologi : 'Tipe B',
              units_100m: Number(row.units_100m) || 2,
              elevation_m: Number(row.elevation_m) || 8,
              dist_transit_m: Number(row.dist_transit_m) || 100,
              bldg_count_100m: Number(row.bldg_count_100m) || 95,
              green_count_100m: Number(row.green_count_100m) || 0,
              heat_proxy_score: Number(row.heat_proxy_score) || 0.70,
              flood_proxy_score: Number(row.flood_proxy_score) || 0.68,
              transit_access_score: Number(row.transit_access_score) || 0.75,
            })
          })
        }
        if (added.length > 0) {
          setCorridors((prev) => [...added, ...prev])
          notify(`Berhasil mengimpor ${added.length} segmen koridor dari ${file.name}.`)
          setPage('audit')
        }
      } catch {
        notify('Format berkas tidak valid. Gunakan CSV/JSON dengan kolom street_name, tipologi, units_100m.')
      }
    }
    reader.readAsText(file)
    e.target.value = ''
  }

  const exportCSV = (rows, filename) => {
    const cols = ['seg_id', 'hub_name', 'street_name', 'tipologi', 'modular_length_m', 'elevation_m', 'dist_transit_m', 'teduh_score_100', 'delta_q_ls', 'v_pori_eff_m3', 'capex_jt', 'opex_yr_jt', 'tco_10yr_jt']
    const csv = [cols.join(','), ...rows.map((r) => cols.map((c) => `"${String(r[c] ?? '').replace(/"/g, '""')}"`).join(','))].join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
    notify(`Berkas ${filename} berhasil diunduh.`)
  }

  const exportJSON = (data, filename) => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
    notify(`Laporan ${filename} berhasil diekspor.`)
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Sticky Clean Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur dark:border-slate-800 dark:bg-[#0B1714]/95">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <button onClick={() => setPage('overview')} className="flex items-center gap-2.5 text-left">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0B3B30] text-white font-bold text-sm tracking-tight">
              TF
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">TEDUH-FLOW</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Perencanaan Koridor Biru-Hijau Jakarta</div>
            </div>
          </button>

          <nav className="hidden md:flex items-center gap-1">
            {[
              { id: 'overview', label: 'Beranda' },
              { id: 'audit', label: 'Audit Koridor' },
              { id: 'optimizer', label: 'Optimasi Anggaran' },
              { id: 'analytics', label: 'Analitik Dampak' },
            ].map((nav) => (
              <button
                key={nav.id}
                onClick={() => setPage(nav.id)}
                className={`rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                  page === nav.id
                    ? 'bg-[#0B3B30] text-white'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                }`}
              >
                {nav.label}
              </button>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setDark((d) => !d)}
              aria-label="Ubah tema"
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              onClick={() => {
                setModalMode('create')
                setActiveItem({
                  seg_id: `JKT-${Date.now().toString().slice(-5)}`,
                  hub_id: 'TNA',
                  hub_name: 'Stasiun Tanah Abang',
                  city: 'Jakarta Pusat',
                  street_name: '',
                  tipologi: 'Tipe B',
                  units_100m: 2,
                  elevation_m: 8,
                  dist_transit_m: 110,
                  bldg_count_100m: 120,
                  green_count_100m: 0,
                  heat_proxy_score: 0.75,
                  flood_proxy_score: 0.72,
                  transit_access_score: 0.82,
                })
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B3B30] px-3.5 py-2 text-sm font-semibold text-white hover:bg-[#082C24] transition"
            >
              <Plus className="h-4 w-4" />
              <span>Catat Koridor</span>
            </button>
          </div>
        </div>
        {/* Mobile nav */}
        <div className="flex md:hidden border-t border-slate-200 dark:border-slate-800 overflow-x-auto px-3 py-1.5 gap-1">
          {[
            { id: 'overview', label: 'Beranda' },
            { id: 'audit', label: 'Audit Koridor' },
            { id: 'optimizer', label: 'Optimasi Anggaran' },
            { id: 'analytics', label: 'Analitik' },
          ].map((nav) => (
            <button
              key={nav.id}
              onClick={() => setPage(nav.id)}
              className={`whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium ${
                page === nav.id ? 'bg-[#0B3B30] text-white' : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              {nav.label}
            </button>
          ))}
        </div>
      </header>

      <input ref={fileInputRef} type="file" accept=".csv,.json" className="hidden" onChange={handleUploadFile} />

      {/* Main Content */}
      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        {page === 'overview' && (
          <div className="space-y-10">
            {/* Hero */}
            <section className="rounded-2xl bg-[#0B3B30] p-7 sm:p-10 text-white shadow-sm">
              <div className="max-w-3xl space-y-4">
                <div className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-teal-100">
                  <MapPin className="h-3.5 w-3.5" />
                  <span>Studi Kasus 3 Simpul Transit Jakarta: Tanah Abang · Manggarai · Kampung Melayu</span>
                </div>
                <h1 className="text-2xl sm:text-4xl font-extrabold tracking-tight leading-tight">
                  Optimasi Spasial Koridor Pejalan Kaki Biru-Hijau untuk Mitigasi Panas dan Genangan
                </h1>
                <p className="text-sm sm:text-base text-teal-50/90 leading-relaxed">
                  TEDUH-FLOW memadukan data jaringan jalan terbuka, elevasi topografi, hidrologi Metode Rasional, dan pemrograman linear bilangan bulat (MILP) untuk memilih ruas prioritas revitalisasi trotoar berdampak tertinggi pada pagu anggaran kota yang terbatas.
                </p>
                <div className="flex flex-wrap gap-3 pt-2">
                  <button
                    onClick={() => setPage('optimizer')}
                    className="inline-flex items-center gap-2 rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-[#0B3B30] hover:bg-teal-50 transition"
                  >
                    <span>Jalankan Optimasi Anggaran</span>
                    <ArrowRight className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-2 rounded-lg border border-white/30 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white hover:bg-white/20 transition"
                  >
                    <Upload className="h-4 w-4" />
                    <span>Unggah CSV / JSON Koridor</span>
                  </button>
                  <button
                    onClick={() => setPage('audit')}
                    className="inline-flex items-center gap-2 rounded-lg border border-white/20 px-4 py-2.5 text-sm font-medium text-teal-50 hover:bg-white/10 transition"
                  >
                    <span>Buka Ledger 60 Koridor</span>
                  </button>
                </div>
              </div>
            </section>

            {/* Live Metrics Bar */}
            <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium">
                  <span>Koridor Teraudit</span>
                  <MapPin className="h-4 w-4 text-[#0D9488]" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{liveKPI.count} Ruas</div>
                <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">Total {liveKPI.totalLenKm.toFixed(1)} km jaringan modular</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium">
                  <span>Potensi Reduksi Debit</span>
                  <Droplets className="h-4 w-4 text-[#0284C7]" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{liveKPI.totalDQ.toFixed(1)} L/s</div>
                <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">C = 0,90 ke 0,35 (I = 100 mm/jam)</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium">
                  <span>Retensi Pori Efektif</span>
                  <Layers className="h-4 w-4 text-[#0D9488]" />
                </div>
                <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">{liveKPI.totalV.toFixed(0)} m³</div>
                <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">Sub-base agregat 30 cm (n = 35%)</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <div className="flex items-center justify-between text-slate-500 dark:text-slate-400 text-xs font-medium">
                  <span>Efisiensi MILP (Rp {budgetMiliar} M)</span>
                  <BarChart3 className="h-4 w-4 text-[#0284C7]" />
                </div>
                <div className="mt-2 text-2xl font-bold text-[#0B3B30] dark:text-teal-300">+{optResult.gainPct.toFixed(1)}%</div>
                <div className="mt-1 text-xs text-slate-500 dark:text-slate-400">Dampak risiko vs alokasi protokol</div>
              </div>
            </section>

            {/* 4-Step Workflow */}
            <section className="space-y-4">
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Alur Kerja Perencanaan Terpadu</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                {[
                  { step: '01', title: 'Akuisisi Data Terbuka', body: 'Menarik jaringan pejalan kaki & halte OpenStreetMap, elevasi SRTM 30 m, dan curah hujan NASA POWER tanpa biaya survei LiDAR mahal.' },
                  { step: '02', title: 'Skoring Risiko Ganda', body: 'Mengukur indeks paparan panas morfologis, cekungan genangan pluvial, serta kedekatan simpul transit (radius 400-600 m).' },
                  { step: '03', title: 'Optimasi Anggaran MILP', body: 'Memilih kombinasi ruas dan tipologi modul Tipe A, B, atau C yang memaksimalkan reduksi limpasan dan risiko di bawah pagu APBD.' },
                  { step: '04', title: 'Ekspor & Uji Pilot 100 m', body: 'Menghasilkan RAB berbasis AHSP, jadwal perawatan anti-clogging 6 bulanan, serta berkas CSV/JSON siap tindak lanjut Dinas Bina Marga.' },
                ].map((s) => (
                  <div key={s.step} className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                    <div className="text-xs font-bold text-[#0D9488]">TAHAP {s.step}</div>
                    <h3 className="mt-1.5 text-sm font-bold text-slate-900 dark:text-white">{s.title}</h3>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">{s.body}</p>
                  </div>
                ))}
              </div>
            </section>

            {/* FAQ */}
            <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">Apakah skor panas satelit menggantikan pengukuran lapangan?</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  Tidak. Data kepadatan bangunan, defisit vegetasi, dan suhu permukaan (LST) dipakai sebagai proksi spasial pemeringkatan awal. Validasi kenyamanan termal aktual (UTCI/WBGT) tetap dilakukan menggunakan sensor mikroklimat pada tahap pilot 100 m.
                </p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">Bagaimana menghadapi tanah lempung dan risiko penyumbatan pori di Jakarta?</h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  Seluruh modul mengadopsi pendekatan detention-first dengan pipa underdrain berlubang menuju box culvert eksisting serta alokasi OPEX perawatan vacuum sweeping dan pembersihan sedimen setiap 6 bulan.
                </p>
              </div>
            </section>
          </div>
        )}

        {page === 'audit' && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold text-slate-900 dark:text-white">Ledger Audit Koridor Zona Transit</h1>
                <p className="text-xs text-slate-500 dark:text-slate-400">Menampilkan {filtered.length} dari {corridors.length} segmen koridor nyata Jakarta.</p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  onClick={() => fileInputRef.current?.click()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-[#10201C] dark:text-slate-200"
                >
                  <Upload className="h-3.5 w-3.5" />
                  <span>Upload CSV/JSON</span>
                </button>
                <button
                  onClick={() => exportCSV(filtered, 'teduh-flow-audit-koridor.csv')}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-[#10201C] dark:text-slate-200"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Ekspor CSV</span>
                </button>
                <button
                  onClick={handleReset}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-[#10201C] dark:text-slate-200"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Reset Data</span>
                </button>
              </div>
            </div>

            {/* Filters */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 rounded-xl border border-slate-200 bg-white p-3.5 dark:border-slate-800 dark:bg-[#10201C]">
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Cari nama jalan atau ID segmen..."
                  className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pl-9 pr-3 text-xs outline-none focus:border-[#0B3B30] dark:border-slate-700 dark:bg-slate-900"
                />
              </div>
              <select
                value={hubFilter}
                onChange={(e) => setHubFilter(e.target.value)}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="ALL">Semua Simpul Transit (3 Zona)</option>
                <option value="TNA">Stasiun Tanah Abang</option>
                <option value="MGR">Stasiun Manggarai</option>
                <option value="KML">Simpul Kampung Melayu-Cawang</option>
              </select>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="ALL">Semua Tipologi Modul</option>
                <option value="Tipe A">Tipe A (Trotoar Sempit 1,8 m)</option>
                <option value="Tipe B">Tipe B (Trotoar Sedang 2,8 m)</option>
                <option value="Tipe C">Tipe C (Koridor Lebar 4,0 m)</option>
              </select>
            </div>

            {/* Table */}
            <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-[#10201C]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600 dark:border-slate-800 dark:bg-slate-900/60 dark:text-slate-300">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Ruas & Simpul</th>
                    <th className="px-3 py-3 font-semibold">Tipologi</th>
                    <th className="px-3 py-3 font-semibold text-right">Panjang</th>
                    <th className="px-3 py-3 font-semibold text-right">Elevasi</th>
                    <th className="px-3 py-3 font-semibold text-right">Skor Risiko</th>
                    <th className="px-3 py-3 font-semibold text-right">Reduksi ΔQ</th>
                    <th className="px-3 py-3 font-semibold text-right">CAPEX (Jt)</th>
                    <th className="px-4 py-3 font-semibold text-right">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {filtered.slice(0, 25).map((c) => (
                    <tr key={c.seg_id} className="hover:bg-slate-50/80 dark:hover:bg-slate-800/40">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900 dark:text-white">{c.street_name}</div>
                        <div className="text-[11px] text-slate-500">{c.hub_name} · {c.seg_id}</div>
                      </td>
                      <td className="px-3 py-3">
                        <span className="inline-flex rounded-md bg-teal-50 px-2 py-0.5 text-[11px] font-semibold text-[#0B3B30] dark:bg-teal-950 dark:text-teal-300">
                          {c.tipologi}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-right">{c.modular_length_m} m</td>
                      <td className="px-3 py-3 text-right">{c.elevation_m} m</td>
                      <td className="px-3 py-3 text-right font-bold text-[#0B3B30] dark:text-teal-300">{c.teduh_score_100.toFixed(1)}</td>
                      <td className="px-3 py-3 text-right text-[#0284C7] font-medium">-{c.delta_q_ls} L/s</td>
                      <td className="px-3 py-3 text-right">Rp {c.capex_jt.toLocaleString('id-ID')}</td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button onClick={() => { setActiveItem(c); setModalMode('detail') }} className="rounded p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800" title="Detail">
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          <button onClick={() => { setActiveItem(c); setModalMode('edit') }} className="rounded p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800" title="Edit">
                            <Edit3 className="h-3.5 w-3.5" />
                          </button>
                          <button onClick={() => handleDelete(c.seg_id, c.street_name)} className="rounded p-1.5 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40" title="Hapus">
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {page === 'optimizer' && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mesin Optimasi Anggaran Spasial (Knapsack-MILP)</h1>
                <p className="text-xs text-slate-500 dark:text-slate-400">Bandingkan alokasi prioritas TEDUH-FLOW terhadap strategi revitalisasi protokol konvensional pada pagu APBD yang sama.</p>
              </div>
              <div className="flex gap-2">
                <button
                  onClick={() => exportCSV(optResult.milpSel, `teduh-flow-prioritas-Rp${budgetMiliar}M.csv`)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B3B30] px-3 py-2 text-xs font-semibold text-white hover:bg-[#082C24]"
                >
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  <span>Ekspor Prioritas CSV</span>
                </button>
                <button
                  onClick={() => exportJSON({ budgetMiliar, scheme: activeScheme, summary: optResult.m, baseline: optResult.b, selected: optResult.milpSel }, `teduh-flow-plan-Rp${budgetMiliar}M.json`)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-[#10201C] dark:text-slate-200"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Ekspor JSON</span>
                </button>
                <button
                  onClick={() => window.print()}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-[#10201C] dark:text-slate-200"
                >
                  <Printer className="h-3.5 w-3.5" />
                  <span>Cetak</span>
                </button>
              </div>
            </div>

            {/* Controls */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
              <div>
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Pagu Anggaran Revitalisasi (APBD / KLB TOD)</label>
                <div className="mt-2 flex flex-wrap gap-2">
                  {[5, 10, 15, 20].map((v) => (
                    <button
                      key={v}
                      onClick={() => setBudgetMiliar(v)}
                      className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                        budgetMiliar === v
                          ? 'bg-[#0B3B30] text-white'
                          : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                      }`}
                    >
                      Rp {v} Miliar
                    </button>
                  ))}
                </div>
              </div>
              <div>
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">Skema Bobot Uji Sensitivitas (Panas / Genangan / Transit)</label>
                <div className="mt-2 flex flex-wrap gap-2">
                  {Object.values(SCHEMES).map((s) => (
                    <button
                      key={s.id}
                      onClick={() => setSchemeId(s.id)}
                      className={`rounded-lg px-3 py-2 text-xs font-semibold transition ${
                        schemeId === s.id
                          ? 'bg-[#0284C7] text-white'
                          : 'border border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300'
                      }`}
                    >
                      {s.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Side-by-side comparison */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl border-2 border-[#0B3B30] bg-white p-5 dark:bg-[#10201C]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wide text-[#0B3B30] dark:text-teal-300">TEDUH-FLOW MILP (Optimal)</span>
                  <span className="rounded-md bg-[#0B3B30] px-2 py-0.5 text-xs font-bold text-white">+{optResult.gainPct.toFixed(1)}% Dampak</span>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Koridor & Panjang</div>
                    <div className="mt-1 text-base font-bold">{optResult.m.n} ruas ({optResult.m.len} m)</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Serapan CAPEX</div>
                    <div className="mt-1 text-base font-bold">Rp {(optResult.m.capex / 1000).toFixed(2)} M</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Reduksi Limpasan ΔQ</div>
                    <div className="mt-1 text-base font-bold text-[#0284C7]">{optResult.m.dq.toFixed(2)} L/s</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Indeks Dampak Risiko</div>
                    <div className="mt-1 text-base font-bold text-[#0B3B30] dark:text-teal-300">{optResult.m.impact.toFixed(2)}</div>
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wide text-slate-500">Baseline Alokasi Protokol</span>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">Pembanding</span>
                </div>
                <div className="mt-4 grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Koridor & Panjang</div>
                    <div className="mt-1 text-base font-bold">{optResult.b.n} ruas ({optResult.b.len} m)</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Serapan CAPEX</div>
                    <div className="mt-1 text-base font-bold">Rp {(optResult.b.capex / 1000).toFixed(2)} M</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Reduksi Limpasan ΔQ</div>
                    <div className="mt-1 text-base font-bold">{optResult.b.dq.toFixed(2)} L/s</div>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">
                    <div className="text-slate-500">Indeks Dampak Risiko</div>
                    <div className="mt-1 text-base font-bold text-slate-600 dark:text-slate-300">{optResult.b.impact.toFixed(2)}</div>
                  </div>
                </div>
              </div>
            </div>

            {/* Manifest of selected corridors */}
            <div className="rounded-xl border border-slate-200 bg-white overflow-x-auto dark:border-slate-800 dark:bg-[#10201C]">
              <div className="border-b border-slate-200 px-4 py-3 text-xs font-bold text-slate-900 dark:border-slate-800 dark:text-white">
                Daftar Ruas Prioritas Terpilih — Pagu Rp {budgetMiliar} Miliar ({activeScheme.name})
              </div>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 dark:bg-slate-900/60 dark:text-slate-300">
                  <tr>
                    <th className="px-4 py-2.5">Ruas Jalan</th>
                    <th className="px-3 py-2.5">Simpul Transit</th>
                    <th className="px-3 py-2.5">Tipologi</th>
                    <th className="px-3 py-2.5 text-right">Panjang</th>
                    <th className="px-3 py-2.5 text-right">Skor</th>
                    <th className="px-3 py-2.5 text-right">Retensi Efektif</th>
                    <th className="px-4 py-2.5 text-right">CAPEX / TCO 10 Thn</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {optResult.milpSel.map((r) => (
                    <tr key={r.seg_id}>
                      <td className="px-4 py-2.5 font-semibold">{r.street_name}</td>
                      <td className="px-3 py-2.5 text-slate-500">{r.hub_name}</td>
                      <td className="px-3 py-2.5">{r.tipologi}</td>
                      <td className="px-3 py-2.5 text-right">{r.modular_length_m} m</td>
                      <td className="px-3 py-2.5 text-right font-bold text-[#0B3B30] dark:text-teal-300">{(r.activeScore * 100).toFixed(1)}</td>
                      <td className="px-3 py-2.5 text-right">{r.v_pori_eff_m3} m³</td>
                      <td className="px-4 py-2.5 text-right">Rp {r.capex_jt} jt / Rp {r.tco_10yr_jt} jt</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {page === 'analytics' && (
          <div className="space-y-6">
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">Analitik Dampak Hidrologi & TCO 10 Tahun</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">Ringkasan agregasi waktu-nyata dari seluruh koridor tersimpan di sesi lokal Anda.</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {['TNA', 'MGR', 'KML'].map((hid) => {
                const sub = corridors.filter((c) => c.hub_id === hid)
                const label = hid === 'TNA' ? 'Stasiun Tanah Abang' : hid === 'MGR' ? 'Stasiun Manggarai' : 'Simpul Kampung Melayu-Cawang'
                const avg = sub.length ? sub.reduce((a, b) => a + b.teduh_score_100, 0) / sub.length : 0
                const dq = sub.reduce((a, b) => a + b.delta_q_ls, 0)
                return (
                  <div key={hid} className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
                    <div className="text-xs font-bold text-[#0D9488]">{hid}</div>
                    <div className="mt-1 text-sm font-bold text-slate-900 dark:text-white">{label}</div>
                    <div className="mt-3 space-y-2 text-xs">
                      <div className="flex justify-between"><span className="text-slate-500">Jumlah Koridor</span><span className="font-semibold">{sub.length} ruas</span></div>
                      <div className="flex justify-between"><span className="text-slate-500">Rerata Skor Risiko</span><span className="font-semibold">{avg.toFixed(1)} / 100</span></div>
                      <div className="flex justify-between"><span className="text-slate-500">Potensi Reduksi ΔQ</span><span className="font-semibold text-[#0284C7]">{dq.toFixed(1)} L/s</span></div>
                    </div>
                  </div>
                )
              })}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-[#10201C]">
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Perbandingan CAPEX & TCO 10 Tahun per 100 m (Acuan AHSP PUPR / DKI)</h2>
              <div className="mt-4 space-y-3 text-xs">
                {[
                  { name: 'Baseline Trotoar Beton (2,8 m)', capex: 220, tco: 310, ratio: '1,00x' },
                  { name: 'TEDUH-FLOW Tipe A (1,8 m)', capex: 275, tco: 455, ratio: '1,47x' },
                  { name: 'TEDUH-FLOW Tipe B (2,8 m)', capex: 395, tco: 635, ratio: '2,05x' },
                  { name: 'TEDUH-FLOW Tipe C (4,0 m)', capex: 560, tco: 880, ratio: '2,84x' },
                ].map((r) => (
                  <div key={r.name}>
                    <div className="flex justify-between mb-1">
                      <span className="font-medium">{r.name}</span>
                      <span className="text-slate-500">CAPEX Rp {r.capex} jt · TCO 10 Thn Rp {r.tco} jt ({r.ratio})</span>
                    </div>
                    <div className="h-2.5 w-full rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
                      <div className="h-full rounded-full bg-[#0B3B30] dark:bg-teal-400" style={{ width: `${(r.tco / 900) * 100}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-200 bg-white py-5 dark:border-slate-800 dark:bg-[#0B1714]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6 text-xs text-slate-500 dark:text-slate-400">
          <div className="flex items-center gap-2.5">
            <img src="/logo-presuniv.png" alt="Logo President University" className="h-7 w-auto object-contain" />
            <div>
              <div className="font-semibold text-slate-700 dark:text-slate-200">TEDUH-FLOW · Tim President University (Informatics · Architecture · Environmental Engineering)</div>
              <div>Purwarupa kerja berbasis data terbuka (OSM, SRTM, NASA POWER) untuk IYIEC 2027. Seluruh parameter konstruksi & hidrologi berstatus pravalidasi pilot 100 m.</div>
            </div>
          </div>
        </div>
      </footer>

      {/* CRUD / Detail Modal */}
      {modalMode && activeItem && (
        <CorridorModal
          mode={modalMode}
          item={activeItem}
          onClose={() => { setModalMode(null); setActiveItem(null) }}
          onSave={handleSaveItem}
        />
      )}

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-5 right-5 z-50 flex items-center gap-2 rounded-xl bg-[#0B3B30] px-4 py-3 text-xs font-medium text-white shadow-lg">
          <CheckCircle2 className="h-4 w-4 text-teal-300" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  )
}

function CorridorModal({ mode, item, onClose, onSave }) {
  const [form, setForm] = useState(item)
  const spec = TYPOLOGY_SPEC[form.tipologi] || TYPOLOGY_SPEC['Tipe B']

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
      <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl dark:bg-[#10201C]">
        <div className="flex items-center justify-between border-b border-slate-200 pb-3 dark:border-slate-800">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            {mode === 'create' ? 'Catat Segmen Koridor Baru' : mode === 'edit' ? 'Edit Parameter Koridor' : 'Detail Teknis Koridor'}
          </h3>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>

        {mode === 'detail' ? (
          <div className="mt-4 space-y-3 text-xs">
            <div className="font-bold text-base text-slate-900 dark:text-white">{item.street_name}</div>
            <div className="text-slate-500">{item.hub_name} ({item.city}) · ID: {item.seg_id}</div>
            <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-900/60">{spec.desc}</div>
            <div className="grid grid-cols-2 gap-2.5">
              <div>Panjang Modular: <b>{item.modular_length_m} m</b></div>
              <div>Elevasi SRTM: <b>{item.elevation_m} m dpl</b></div>
              <div>Jarak Halte: <b>{item.dist_transit_m} m</b></div>
              <div>Skor Prioritas: <b>{item.teduh_score_100}/100</b></div>
              <div>Reduksi Debit ΔQ: <b>-{item.delta_q_ls} L/s</b></div>
              <div>Retensi Efektif: <b>{item.v_pori_eff_m3} m³</b></div>
              <div>CAPEX Awal: <b>Rp {item.capex_jt} jt</b></div>
              <div>TCO 10 Tahun: <b>Rp {item.tco_10yr_jt} jt</b></div>
            </div>
          </div>
        ) : (
          <form
            className="mt-4 space-y-3 text-xs"
            onSubmit={(e) => {
              e.preventDefault()
              if (!form.street_name.trim()) return
              onSave(form)
            }}
          >
            <div>
              <label className="font-semibold">Nama Ruas Jalan / Koridor</label>
              <input
                required
                value={form.street_name}
                onChange={(e) => setForm({ ...form, street_name: e.target.value })}
                placeholder="Mis. Jalan KH Mas Mansyur Segmen Utara"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="font-semibold">Simpul Transit</label>
                <select
                  value={form.hub_id}
                  onChange={(e) => {
                    const id = e.target.value
                    const name = id === 'TNA' ? 'Stasiun Tanah Abang' : id === 'MGR' ? 'Stasiun Manggarai' : 'Simpul Kampung Melayu-Cawang'
                    setForm({ ...form, hub_id: id, hub_name: name })
                  }}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900"
                >
                  <option value="TNA">Stasiun Tanah Abang</option>
                  <option value="MGR">Stasiun Manggarai</option>
                  <option value="KML">Kampung Melayu-Cawang</option>
                </select>
              </div>
              <div>
                <label className="font-semibold">Tipologi Modul</label>
                <select
                  value={form.tipologi}
                  onChange={(e) => setForm({ ...form, tipologi: e.target.value })}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900"
                >
                  <option value="Tipe A">Tipe A (1,8 m)</option>
                  <option value="Tipe B">Tipe B (2,8 m)</option>
                  <option value="Tipe C">Tipe C (4,0 m)</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="font-semibold">Unit (×100 m)</label>
                <input type="number" min="1" max="10" value={form.units_100m} onChange={(e) => setForm({ ...form, units_100m: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
              <div>
                <label className="font-semibold">Elevasi (m)</label>
                <input type="number" step="0.5" value={form.elevation_m} onChange={(e) => setForm({ ...form, elevation_m: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
              <div>
                <label className="font-semibold">Jarak Halte (m)</label>
                <input type="number" value={form.dist_transit_m} onChange={(e) => setForm({ ...form, dist_transit_m: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="font-semibold">Skor Panas (0-1)</label>
                <input type="number" step="0.05" min="0" max="1" value={form.heat_proxy_score} onChange={(e) => setForm({ ...form, heat_proxy_score: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
              <div>
                <label className="font-semibold">Skor Genangan (0-1)</label>
                <input type="number" step="0.05" min="0" max="1" value={form.flood_proxy_score} onChange={(e) => setForm({ ...form, flood_proxy_score: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
              <div>
                <label className="font-semibold">Skor Transit (0-1)</label>
                <input type="number" step="0.05" min="0" max="1" value={form.transit_access_score} onChange={(e) => setForm({ ...form, transit_access_score: Number(e.target.value) })} className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 dark:border-slate-700 dark:bg-slate-900" />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-3">
              <button type="button" onClick={onClose} className="rounded-lg border border-slate-300 px-4 py-2 font-semibold">Batal</button>
              <button type="submit" className="rounded-lg bg-[#0B3B30] px-4 py-2 font-semibold text-white">Simpan Koridor</button>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
