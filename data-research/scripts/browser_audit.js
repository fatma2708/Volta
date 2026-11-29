// VOLTA phase 1 - portage sans dépendance de scripts/data_audit.py.
// Sert à auditer les jeux complets dans la session de navigateur qui les a téléchargés
// (l'environnement d'analyse ne pouvait pas joindre Yahoo). tests/test_pipeline.py exécute ce fichier
// avec Node sur les fixtures réelles et vérifie qu'il concorde avec l'implémentation Python.
// Usage : volta.auditAll({slug: {text, retrieved_at_utc}}) -> {report, flags}
(function (root) {
  const LAMBDA = 0.94, RZ_RET = 5, CZ_RET = 4, RZ_VOL = 5, RZ_GAP = 6, BENCH_Z = 3, VOL_Z = 3, REVERSAL = 0.8;
  const isNum = (x) => typeof x === 'number' && Number.isFinite(x);
  const median = (a) => { const s = a.filter(isNum).sort((x, y) => x - y); const n = s.length; if (!n) return NaN; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
  const robustZ = (a) => { const m = median(a); const mad = median(a.map((x) => Math.abs(x - m))); return a.map((x) => (isNum(x) && mad > 0 ? (x - m) / (1.4826 * mad) : NaN)); };
  const mean = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const std = (a) => { const m = mean(a); return Math.sqrt(a.reduce((s, x) => s + (x - m) ** 2, 0) / (a.length - 1)); };
  const skew = (a) => { const n = a.length, m = mean(a); const m2 = a.reduce((s, x) => s + (x - m) ** 2, 0) / n, m3 = a.reduce((s, x) => s + (x - m) ** 3, 0) / n; return (Math.sqrt(n * (n - 1)) / (n - 2)) * (m3 / m2 ** 1.5); };
  const kurt = (a) => { const n = a.length, m = mean(a); const s2 = a.reduce((s, x) => s + (x - m) ** 2, 0), s4 = a.reduce((s, x) => s + (x - m) ** 4, 0); return ((n * (n + 1) * (n - 1)) / ((n - 2) * (n - 3))) * (s4 / s2 ** 2) - (3 * (n - 1) ** 2) / ((n - 2) * (n - 3)); };
  const berlinDate = (ts) => new Date(ts * 1000).toLocaleDateString('sv-SE', { timeZone: 'Europe/Berlin' });
  const berlinTime = (ts) => new Date(ts * 1000).toLocaleTimeString('sv-SE', { timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit' });
  const f32 = (x) => { if (!isNum(x)) return NaN; const t = Math.fround(x); for (let p = 1; p < 10; p++) { const c = parseFloat(x.toPrecision(p)); if (Math.fround(c) === t) return c; } return x; };

  // Calendrier Xetra (mêmes règles que xetra_calendar.py)
  const iso = (y, m, d) => `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
  const addDays = (s, n) => { const d = new Date(s + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  const easter = (y) => { const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451), mo = Math.floor((h + l - 7 * m + 114) / 31), da = ((h + l - 7 * m + 114) % 31) + 1; return iso(y, mo, da); };
  const holidays = (y) => { const e = easter(y); const extra = {}; if (y <= 2021) { extra[addDays(e, 50)] = 'Whit Monday (closed until 2021)'; extra[iso(y, 10, 3)] = 'German Unity Day (closed until 2021)'; } if (y === 2017) extra['2017-10-31'] = 'Reformation Day 2017 (one-off)'; return { ...extra, [iso(y, 1, 1)]: "New Year's Day", [addDays(e, -2)]: 'Good Friday', [addDays(e, 1)]: 'Easter Monday', [iso(y, 5, 1)]: 'Labour Day', [iso(y, 12, 24)]: 'Christmas Eve', [iso(y, 12, 25)]: 'Christmas Day', [iso(y, 12, 26)]: 'Boxing Day', [iso(y, 12, 31)]: "New Year's Eve" }; };
  const holidayName = (s) => holidays(+s.slice(0, 4))[s] || null;
  const expectedSessions = (a, b) => { const out = []; for (let s = a; s <= b; s = addDays(s, 1)) { const wd = new Date(s + 'T12:00:00Z').getUTCDay(); if (wd !== 0 && wd !== 6 && !holidayName(s)) out.push(s); } return out; };

  function parse(text) {
    const res = JSON.parse(text).chart.result[0], q = res.indicators.quote[0], adj = res.indicators.adjclose[0].adjclose;
    const rows = res.timestamp.map((t, i) => ({ date: berlinDate(t), time: berlinTime(t), t, open: q.open[i], high: q.high[i], low: q.low[i], close: q.close[i], adj_close: adj[i], volume: q.volume[i] }));
    const events = []; for (const [kind, items] of Object.entries(res.events || {})) for (const it of Object.values(items)) events.push({ event: kind, ex_date: berlinDate(it.date), amount: it.amount ?? null });
    events.sort((a, b) => (a.ex_date < b.ex_date ? -1 : 1));
    return { rows, events, meta: res.meta };
  }

  function auditInstrument(slug, text, retrievedAt) {
    const { rows, events, meta } = parse(text);
    const isIndex = meta.instrumentType === 'INDEX';
    const rep = { slug, symbol: meta.symbol, name: meta.longName, exchange: meta.fullExchangeName, currency: meta.currency, instrument_type: meta.instrumentType };
    const cols = ['open', 'high', 'low', 'close', 'adj_close', 'volume'];
    rep.schema = { rows: rows.length, missing_per_column: Object.fromEntries(cols.map((c) => [c, rows.filter((r) => r[c] === null).length])), first_date: rows[0].date, last_date: rows.at(-1).date };
    const phantom = rows.filter((r) => ['open', 'high', 'low', 'close', 'volume'].every((c) => r[c] === null));
    const partial = rows.filter((r) => r.close === null && !phantom.includes(r));
    const times = {}; rows.forEach((r) => { times[r.time] = (times[r.time] || 0) + 1; });
    rep.integrity = { duplicate_dates: rows.length - new Set(rows.map((r) => r.date)).size, timestamps_strictly_increasing: rows.every((r, i) => i === 0 || r.t > rows[i - 1].t), weekend_rows: rows.filter((r) => [0, 6].includes(new Date(r.date + 'T12:00:00Z').getUTCDay())).length, session_start_local_times: times, phantom_rows_all_null: phantom.map((r) => ({ date: r.date, xetra_holiday: holidayName(r.date) })), partial_rows_close_null: partial.map((r) => ({ date: r.date, open: r.open, high: r.high, low: r.low, volume: r.volume })) };
    const v = rows.filter((r) => !phantom.includes(r) && !partial.includes(r)).sort((a, b) => (a.date < b.date ? -1 : 1)).map((r) => ({ ...r, open: f32(r.open), high: f32(r.high), low: f32(r.low), close: f32(r.close), adj_close: f32(r.adj_close) }));
    const exp = expectedSessions(v[0].date, v.at(-1).date), have = new Set(v.map((r) => r.date)), expSet = new Set(exp);
    rep.calendar = { valid_sessions: v.length, expected_xetra_sessions: exp.length, missing_sessions: exp.filter((d) => !have.has(d)), sessions_on_rule_holidays_or_weekends: [...have].filter((d) => !expSet.has(d)).map((d) => ({ date: d, holiday: holidayName(d) })) };
    const px = v.flatMap((r) => [r.open, r.high, r.low, r.close, r.adj_close]);
    const nz = v.filter((r) => r.volume > 0);
    rep.numeric = { non_finite_prices: px.filter((x) => !isNum(x)).length, non_positive_prices: px.filter((x) => x <= 0).length, negative_volume: v.filter((r) => r.volume < 0).length, zero_volume_rows: v.filter((r) => r.volume === 0).length, first_nonzero_volume_date: nz.length ? nz[0].date : null };
    const rules = { high_ge_open: (r) => r.high >= r.open, high_ge_close: (r) => r.high >= r.close, high_ge_low: (r) => r.high >= r.low, low_le_open: (r) => r.low <= r.open, low_le_close: (r) => r.low <= r.close, prices_positive: (r) => r.open > 0 && r.high > 0 && r.low > 0 && r.close > 0 };
    const flags = [];
    v.forEach((r) => { r.broken = Object.keys(rules).filter((k) => !rules[k](r)); r.flat_bar = r.open === r.high && r.high === r.low && r.low === r.close; });
    rep.ohlc = { violations_per_rule: Object.fromEntries(Object.keys(rules).map((k) => [k, v.filter((r) => r.broken.includes(k)).length])), rows_with_violation: v.filter((r) => r.broken.length).map((r) => ({ date: r.date, open: r.open, high: r.high, low: r.low, close: r.close, rules: r.broken })), flat_bars: v.filter((r) => r.flat_bar).map((r) => r.date) };
    v.filter((r) => r.broken.length).forEach((r) => flags.push({ slug, date: r.date, check: 'ohlc_violation', value: null, detail: r.broken.join(', ') }));

    // rendements
    const posOf = (d) => { let lo = 0, hi = exp.length; while (lo < hi) { const m = (lo + hi) >> 1; if (exp[m] < d) lo = m + 1; else hi = m; } return lo; };
    v.forEach((r, i) => {
      const p = v[i - 1];
      r.sessions_spanned = p ? posOf(r.date) - posOf(p.date) : NaN;
      r.ret_simple_adj = p ? r.adj_close / p.adj_close - 1 : NaN; r.ret_log_adj = p ? Math.log(r.adj_close / p.adj_close) : NaN;
      r.ret_simple_close = p ? r.close / p.close - 1 : NaN; r.ret_log_close = p ? Math.log(r.close / p.close) : NaN;
      r.gap_log = p ? Math.log(r.open / p.close) : NaN;
    });
    const zr = robustZ(v.map((r) => r.ret_log_adj)), zg = robustZ(v.map((r) => r.gap_log));
    const rr = v.map((r) => r.ret_log_adj).filter(isNum);
    let k = 0; let variance = rr.length > 20 ? std(rr.slice(0, 20)) ** 2 : NaN;
    v.forEach((r, i) => { r.z_robust = zr[i]; r.z_gap = zg[i]; if (!isNum(r.ret_log_adj)) { r.sigma = NaN; return; } r.sigma = k >= 20 ? Math.sqrt(variance) : NaN; if (k >= 20) variance = LAMBDA * variance + (1 - LAMBDA) * r.ret_log_adj ** 2; k++; r.z_cond = r.ret_log_adj / r.sigma; });
    const lv = v.map((r) => (r.volume > 0 ? Math.log(r.volume) : NaN));
    v.forEach((r, i) => {
      r.volume_z = NaN;
      if (isIndex) return;
      const w = lv.slice(Math.max(0, i - 60), i).filter(isNum);
      if (w.length >= 20 && isNum(lv[i])) { const m = median(w); const mad = median(w.map((x) => Math.abs(x - m))); r.volume_z = (lv[i] - m) / (1.4826 * mad); }
    });
    const exDates = new Set(events.map((e) => e.ex_date));
    v.forEach((r) => { r.ret_flag = Math.abs(r.z_robust) >= RZ_RET || Math.abs(r.z_cond) >= CZ_RET; r.gap_flag = Math.abs(r.z_gap) >= RZ_GAP; r.volume_spike = r.volume_z >= RZ_VOL; r.multi_session_return = r.sessions_spanned > 1; r.corporate_action_exdate = exDates.has(r.date); });
    const iMin = v.findIndex((r) => r.ret_log_adj === Math.min(...rr)), iMax = v.findIndex((r) => r.ret_log_adj === Math.max(...rr));
    rep.returns = { n: rr.length, mean_daily: mean(rr), std_daily: std(rr), annualized_vol_full_sample: std(rr) * Math.sqrt(252), skew: skew(rr), excess_kurtosis: kurt(rr), min: { date: v[iMin].date, log: v[iMin].ret_log_adj, simple: v[iMin].ret_simple_adj }, max: { date: v[iMax].date, log: v[iMax].ret_log_adj, simple: v[iMax].ret_simple_adj }, flagged_returns: v.filter((r) => r.ret_flag).length, flagged_gaps: v.filter((r) => r.gap_flag).length, volume_spikes: v.filter((r) => r.volume_spike).length, multi_session_returns: v.filter((r) => r.multi_session_return).length };
    v.forEach((r, i) => {
      if (r.ret_flag) flags.push({ slug, date: r.date, check: 'extreme_return', value: r.ret_simple_adj, detail: `log=${r.ret_log_adj.toFixed(4)} z_robust=${r.z_robust.toFixed(1)} z_cond=${isNum(r.z_cond) ? r.z_cond.toFixed(1) : 'nan'}` });
      if (r.gap_flag) flags.push({ slug, date: r.date, check: 'overnight_gap', value: Math.expm1(r.gap_log), detail: `open=${r.open} prev_close=${v[i - 1].close} z_gap=${r.z_gap.toFixed(1)}` });
      if (r.volume_spike) flags.push({ slug, date: r.date, check: 'volume_spike', value: r.volume, detail: `volume_z=${r.volume_z.toFixed(1)} vs trailing 60 sessions` });
    });
    const steps = [];
    v.forEach((r, i) => { if (!i) return; const ratio = (v[i - 1].adj_close / v[i - 1].close) / (r.adj_close / r.close); if (Math.abs(ratio - 1) > 1e-5) { const ev = events.find((e) => e.ex_date === r.date); const expd = ev && ev.event === 'dividends' ? 1 - ev.amount / v[i - 1].close : null; steps.push({ date: r.date, implied_ratio: ratio, event: ev ? ev.event : null, amount: ev ? ev.amount : null, prev_close: v[i - 1].close, expected_ratio_crsp: expd, abs_diff: expd === null ? null : Math.abs(ratio - expd) }); } });
    const stepDates = new Set(steps.map((s) => s.date));
    rep.adjustment = { events, factor_steps: steps, events_without_factor_step: [...exDates].filter((d) => !stepDates.has(d)) };
    if (retrievedAt) { const t = Date.parse(retrievedAt) / 1000; const last = v.at(-1).date; rep.last_bar = { retrieved_at_local: `${berlinDate(t)} ${berlinTime(t)}`, last_valid_session: last, last_valid_session_may_be_partial: last === berlinDate(t) && berlinTime(t) < '17:40' }; }
    return { rep, v, flags, events };
  }

  function align(a, b, ca, cb) {
    const ma = new Map(a.map((r) => [r.date, r[ca]])), mb = new Map(b.map((r) => [r.date, r[cb]]));
    const lo = [a[0].date, b[0].date].sort()[1], hi = [a.at(-1).date, b.at(-1).date].sort()[0];
    const inA = a.filter((r) => r.date >= lo && r.date <= hi).map((r) => r.date), inB = b.filter((r) => r.date >= lo && r.date <= hi).map((r) => r.date);
    const common = inA.filter((d) => mb.has(d));
    const ra = [], rb = []; for (let i = 1; i < common.length; i++) { ra.push(Math.log(ma.get(common[i]) / ma.get(common[i - 1]))); rb.push(Math.log(mb.get(common[i]) / mb.get(common[i - 1]))); }
    const mA = mean(ra), mB = mean(rb); const cov = ra.reduce((s, x, i) => s + (x - mA) * (rb[i] - mB), 0) / (ra.length - 1);
    return { asset_col: ca, bench_col: cb, overlap: [lo, hi], asset_only_dates: inA.filter((d) => !mb.has(d)), bench_only_dates: inB.filter((d) => !ma.has(d)), aligned_sessions: common.length, aligned_returns: ra.length, corr_daily_log_returns: cov / (std(ra) * std(rb)), beta_full_sample_ols: cov / std(rb) ** 2, ann_vol_asset: std(ra) * Math.sqrt(252), ann_vol_bench: std(rb) * Math.sqrt(252) };
  }

  function auditAll(inputs) {
    const res = {}; for (const [slug, x] of Object.entries(inputs)) res[slug] = auditInstrument(slug, x.text, x.retrieved_at_utc);
    const report = { instruments: Object.fromEntries(Object.entries(res).map(([s, r]) => [s, r.rep])), alignment: {} };
    let flags = Object.values(res).flatMap((r) => r.flags);
    if (res.siemens_energy && res.dax_price) {
      const A = res.siemens_energy.v, B = res.dax_price.v;
      report.alignment.price_vs_dax_price_index = align(A, B, 'close', 'close');
      if (res.dax) {
        report.alignment.total_return_vs_dax_tr = align(A, res.dax.v, 'adj_close', 'close');
        const tr = new Map(res.dax.v.map((r, i, arr) => [r.date, i ? Math.log(r.close / arr[i - 1].close) : NaN])), pr = new Map(B.map((r, i, arr) => [r.date, i ? Math.log(r.close / arr[i - 1].close) : NaN]));
        const byYear = {}; for (const [d, x] of tr) { const y = pr.get(d); if (isNum(x) && isNum(y)) byYear[d.slice(0, 4)] = (byYear[d.slice(0, 4)] || 0) + (x - y); }
        report.alignment.dax_tr_minus_price_log_return_by_year = byYear;
      }
      const bv = new Map(B.map((r) => [r.date, r])), av = A, idx = new Map(A.map((r, i) => [r.date, i]));
      flags = flags.map((f) => {
        if (f.slug !== 'siemens_energy') return f;
        if (f.check !== 'extreme_return') return { ...f, suggested_label: { ohlc_violation: 'potential_data_error' }[f.check] || 'unknown_anomaly', evidence: '' };
        const i = idx.get(f.date), r = av[i], nxt = av[i + 1] ? av[i + 1].ret_log_adj : NaN, b = bv.get(f.date);
        const bz = b ? b.z_robust : NaN, vz = r.volume_z;
        let lab = 'unknown_anomaly';
        if (r.corporate_action_exdate) lab = 'corporate_action';
        else if (isNum(bz) && Math.abs(bz) >= BENCH_Z && Math.sign(bz) === Math.sign(r.ret_log_adj)) lab = 'genuine_market_movement (market-wide)';
        else if (isNum(vz) && vz >= VOL_Z) lab = 'genuine_market_movement (idiosyncratic, volume-confirmed)';
        else if (isNum(nxt) && Math.sign(nxt) === -Math.sign(r.ret_log_adj) && Math.abs(nxt) >= REVERSAL * Math.abs(r.ret_log_adj)) lab = 'potential_data_error (full reversal, no volume)';
        return { ...f, suggested_label: lab, evidence: `bench_z=${isNum(bz) ? bz.toFixed(1) : 'nan'} bench_ret=${b ? (100 * b.ret_simple_adj).toFixed(2) + '%' : 'nan'}; volume_z=${isNum(vz) ? vz.toFixed(1) : 'nan'}; next_log=${isNum(nxt) ? nxt.toFixed(4) : 'nan'}` };
      });
    }
    flags.sort((a, b) => (a.slug + a.date < b.slug + b.date ? -1 : a.slug + a.date > b.slug + b.date ? 1 : 0));
    return { report, flags, validated: Object.fromEntries(Object.entries(res).map(([s, r]) => [s, r.v])) };
  }

  root.volta = { auditAll, auditInstrument, f32, expectedSessions, holidayName };
  if (typeof module !== 'undefined') module.exports = root.volta;
})(typeof window !== 'undefined' ? window : globalThis);
