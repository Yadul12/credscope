/* CredScope Static Analytical Workbench — Client-Side Engine */
(() => {
  'use strict';

  const state = {
    data: {},
    filters: {
      startMonth: '',
      endMonth: '',
      product: 'ALL',
      tier: 'ALL',
      region: 'ALL',
    },
    tenureMode: 'aggregate',
    charts: {},
    tableSorts: {},
    activeTab: 'overview',
  };

  const COLORS = {
    emerald: '#10b981',
    blue: '#3b82f6',
    amber: '#f59e0b',
    rose: '#ef4444',
    orange: '#f97316',
    violet: '#8b5cf6',
    cyan: '#06b6d4',
    slate: '#64748b',
  };

  const BUCKET_ORDER = [
    'Paid Off',
    'Current (0 DPD)',
    '1-29 DPD',
    '30-59 DPD',
    '60-89 DPD',
    '90+ DPD (Default)',
  ];

  // Formatters
  const fmtInt = (v) => (v == null || isNaN(v) ? '0' : Math.round(v).toLocaleString('en-US'));
  const fmtPct = (v, d = 2) => (v == null || isNaN(v) ? '0.00%' : `${Number(v).toFixed(d)}%`);
  const fmtUsdCompact = (v) => {
    if (v == null || isNaN(v)) return '$0';
    const abs = Math.abs(v);
    const sign = v < 0 ? '-' : '';
    if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
    if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(2)}M`;
    if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
    return `${sign}$${abs.toFixed(2)}`;
  };
  const fmtUsdFull = (v) =>
    v == null || isNaN(v)
      ? '$0.00'
      : (v < 0 ? '-' : '') + '$' + Math.abs(Number(v)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const esc = (s) =>
    String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');

  // Chart.js defaults
  Chart.defaults.color = '#94a3b8';
  Chart.defaults.borderColor = 'rgba(148, 163, 184, 0.12)';
  Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
  Chart.defaults.font.size = 11;

  function renderChart(id, config) {
    const canvas = document.getElementById(id);
    if (!canvas) return;
    if (state.charts[id]) {
      state.charts[id].destroy();
    }
    state.charts[id] = new Chart(canvas.getContext('2d'), config);
  }

  async function loadAllData() {
    const files = ['metadata', 'overview', 'trends', 'segments', 'deep_dive', 'insights'];
    const loaded = await Promise.all(
      files.map((f) =>
        fetch(`./data/${f}.json`).then((r) => {
          if (!r.ok) throw new Error(`Failed to load ./data/${f}.json (${r.status})`);
          return r.json();
        })
      )
    );
    files.forEach((f, idx) => {
      state.data[f] = loaded[idx];
    });
  }

  function populateFilters() {
    const meta = state.data.metadata;
    const months = meta.filters.months;
    const startSel = document.getElementById('flt-start-month');
    const endSel = document.getElementById('flt-end-month');
    startSel.innerHTML = months.map((m) => `<option value="${m}">${m}</option>`).join('');
    endSel.innerHTML = months.map((m) => `<option value="${m}">${m}</option>`).join('');
    startSel.value = months[0];
    endSel.value = months[months.length - 1];
    state.filters.startMonth = months[0];
    state.filters.endMonth = months[months.length - 1];

    const fillSelect = (id, items, allLabel) => {
      const el = document.getElementById(id);
      el.innerHTML = `<option value="ALL">${allLabel}</option>` + items.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
      el.value = 'ALL';
    };
    fillSelect('flt-product', meta.filters.products, 'All Products (6)');
    fillSelect('flt-tier', meta.filters.credit_tiers, 'All Credit Tiers (4)');
    fillSelect('flt-region', meta.filters.regions, 'All Regions (4)');
  }

  function filterCubes() {
    const { startMonth, endMonth, product, tier, region } = state.filters;
    const match = (row) => {
      if (row.m < startMonth || row.m > endMonth) return false;
      if (product !== 'ALL' && row.p !== product) return false;
      if (tier !== 'ALL' && row.t !== tier) return false;
      if (region !== 'ALL' && row.r !== region) return false;
      return true;
    };
    const loans = state.data.overview.loan_cube.filter(match);
    const apps = state.data.overview.app_cube.filter(match);
    return { loans, apps };
  }

  function aggregateFilteredKPIs(loans, apps) {
    let nApps = 0, nApproved = 0, nRejected = 0, nWithdrawn = 0, nAppDisb = 0, reqAmt = 0;
    for (const a of apps) {
      nApps += a.apps;
      nApproved += a.app;
      nRejected += a.rej;
      nWithdrawn += a.wdr;
      nAppDisb += a.disb;
      reqAmt += a.req;
    }

    let nLoans = 0, active = 0, paidOff = 0, defaults = 0;
    let prin = 0, openP = 0, paid = 0, prinP = 0, intP = 0, feeP = 0, rec = 0;
    let sdue = 0, ecoll = 0, inst = 0, ontime = 0, missed = 0;
    let ead = 0, p30 = 0, p60 = 0, p90 = 0, wairN = 0;
    const bCounts = [0, 0, 0, 0, 0, 0];
    const bBals = [0, 0, 0, 0, 0, 0];

    for (const l of loans) {
      nLoans += l.n;
      active += l.act;
      paidOff += l.po;
      defaults += l.def;
      prin += l.prin;
      openP += l.open_p;
      paid += l.paid;
      prinP += l.prin_p;
      intP += l.int_p;
      feeP += l.fee_p;
      rec += l.rec;
      sdue += l.sdue;
      ecoll += l.ecoll;
      inst += l.inst;
      ontime += l.ontime;
      missed += l.missed;
      ead += l.ead;
      p30 += l.p30;
      p60 += l.p60;
      p90 += l.p90;
      wairN += l.wair_n;
      for (let i = 0; i < 6; i++) {
        bCounts[i] += l.bc[i];
        bBals[i] += l.bb[i];
      }
    }

    return {
      nApps,
      nApproved,
      nRejected,
      nWithdrawn,
      nAppDisb,
      reqAmt,
      approvalRate: nApps > 0 ? (nApproved / nApps) * 100 : 0,
      pullThroughRate: nApproved > 0 ? (nAppDisb / nApproved) * 100 : 0,
      nLoans,
      active,
      paidOff,
      defaults,
      totalDisbursed: prin,
      outstandingPrincipal: openP,
      totalRepayments: paid,
      principalPaid: prinP,
      interestPaid: intP,
      lateFeesPaid: feeP,
      totalRecoveries: rec,
      schedDue: sdue,
      effColl: ecoll,
      collectionEfficiency: sdue > 0 ? (ecoll / sdue) * 100 : 0,
      onTimeRate: inst > 0 ? (ontime / inst) * 100 : 0,
      overdueRate: inst > 0 ? (missed / inst) * 100 : 0,
      defaultRateCount: nLoans > 0 ? (defaults / nLoans) * 100 : 0,
      par30Rate: openP > 0 ? (p30 / openP) * 100 : 0,
      par60Rate: openP > 0 ? (p60 / openP) * 100 : 0,
      par90Rate: openP > 0 ? (p90 / openP) * 100 : 0,
      par30Bal: p30,
      par60Bal: p60,
      par90Bal: p90,
      ead,
      recoveryRate: ead > 0 ? (rec / ead) * 100 : 0,
      wair: prin > 0 ? wairN / prin : 0,
      avgLoanAmount: nLoans > 0 ? prin / nLoans : 0,
      bCounts,
      bBals,
    };
  }

  function renderKPIStrip(k) {
    const defs = state.data.metadata.metric_definitions;
    const cards = [
      {
        key: 'applications',
        label: 'Loan Applications',
        val: fmtInt(k.nApps),
        sub: `${fmtInt(k.nApproved)} approved (${fmtPct(k.approvalRate)})`,
        cls: 'good',
      },
      {
        key: 'total_disbursed',
        label: 'Loan Disbursements',
        val: fmtUsdCompact(k.totalDisbursed),
        sub: `${fmtInt(k.nLoans)} funded • Avg ${fmtUsdCompact(k.avgLoanAmount)}`,
        cls: '',
      },
      {
        key: 'outstanding_principal',
        label: 'Outstanding Principal',
        val: fmtUsdCompact(k.outstandingPrincipal),
        sub: `${fmtInt(k.active + k.defaults)} open • ${fmtInt(k.paidOff)} paid off`,
        cls: '',
      },
      {
        key: 'total_repayments',
        label: 'Total Repayments',
        val: fmtUsdCompact(k.totalRepayments),
        sub: `Int ${fmtUsdCompact(k.interestPaid)} • WAIR ${fmtPct(k.wair)}`,
        cls: 'good',
      },
      {
        key: 'collection_efficiency',
        label: 'Collection Efficiency',
        val: fmtPct(k.collectionEfficiency),
        sub: `On-time ${fmtPct(k.onTimeRate)} • Overdue ${fmtPct(k.overdueRate)}`,
        cls: k.collectionEfficiency >= 90 ? 'good' : 'warn',
      },
      {
        key: 'default_rate',
        label: 'Default Rate (90+ DPD)',
        val: fmtPct(k.defaultRateCount),
        sub: `${fmtInt(k.defaults)} defaulted loans`,
        cls: k.defaultRateCount > 15 ? 'bad' : 'warn',
      },
      {
        key: 'par',
        label: 'PAR 30 / PAR 60 / PAR 90',
        val: `${k.par30Rate.toFixed(2)}% / ${k.par60Rate.toFixed(2)}% / ${k.par90Rate.toFixed(2)}%`,
        sub: `PAR30 ${fmtUsdCompact(k.par30Bal)} • PAR90 ${fmtUsdCompact(k.par90Bal)}`,
        cls: k.par30Rate > 22 ? 'bad' : 'warn',
      },
      {
        key: 'recovery_rate',
        label: 'Post-Default Recovery',
        val: fmtPct(k.recoveryRate),
        sub: `${fmtUsdCompact(k.totalRecoveries)} on ${fmtUsdCompact(k.ead)} EAD`,
        cls: k.recoveryRate >= 30 ? 'good' : 'warn',
      },
    ];

    document.getElementById('kpi-strip').innerHTML = cards
      .map(
        (c) => `
      <div class="kpi-card">
        <div class="kpi-top">
          <span class="kpi-label">${esc(c.label)}</span>
          <button class="kpi-help" data-metric="${esc(c.key)}" title="Metric definition" type="button">?</button>
        </div>
        <div class="kpi-value">${esc(c.val)}</div>
        <div class="kpi-sub ${c.cls}">${esc(c.sub)}</div>
      </div>`
      )
      .join('');

    document.getElementById('active-slice-badge').textContent = `${fmtInt(k.nLoans)} loans • ${fmtInt(k.nApps)} apps`;
  }

  // Group helper over filtered loan_cube
  function groupLoans(loans, keyProp) {
    const map = new Map();
    for (const l of loans) {
      const key = l[keyProp];
      if (!map.has(key)) {
        map.set(key, {
          key,
          n: 0,
          def: 0,
          prin: 0,
          open_p: 0,
          int_p: 0,
          rec: 0,
          ead: 0,
          p30: 0,
          p60: 0,
          p90: 0,
          sdue: 0,
          ecoll: 0,
          wair_n: 0,
        });
      }
      const g = map.get(key);
      g.n += l.n;
      g.def += l.def;
      g.prin += l.prin;
      g.open_p += l.open_p;
      g.int_p += l.int_p;
      g.rec += l.rec;
      g.ead += l.ead;
      g.p30 += l.p30;
      g.p60 += l.p60;
      g.p90 += l.p90;
      g.sdue += l.sdue;
      g.ecoll += l.ecoll;
      g.wair_n += l.wair_n;
    }
    return Array.from(map.values()).map((g) => {
      const unrecEad = Math.max(0, g.ead - g.rec);
      const netSpread = g.prin > 0 ? ((g.int_p - unrecEad) / g.prin) * 100 : 0;
      return {
        ...g,
        defaultRate: g.n > 0 ? (g.def / g.n) * 100 : 0,
        par30: g.open_p > 0 ? (g.p30 / g.open_p) * 100 : 0,
        par60: g.open_p > 0 ? (g.p60 / g.open_p) * 100 : 0,
        par90: g.open_p > 0 ? (g.p90 / g.open_p) * 100 : 0,
        collEff: g.sdue > 0 ? (g.ecoll / g.sdue) * 100 : 0,
        recRate: g.ead > 0 ? (g.rec / g.ead) * 100 : 0,
        wair: g.prin > 0 ? g.wair_n / g.prin : 0,
        unrecEad,
        netSpread,
      };
    });
  }

  function renderOverviewChartsAndTable(loans, k) {
    // 1. Monthly Disbursements & Default Rate
    const byMonth = groupLoans(loans, 'm').sort((a, b) => a.key.localeCompare(b.key));
    renderChart('chart-ov-disb', {
      type: 'bar',
      data: {
        labels: byMonth.map((r) => r.key),
        datasets: [
          {
            label: 'Disbursed Principal ($M)',
            data: byMonth.map((r) => +(r.prin / 1e6).toFixed(2)),
            backgroundColor: 'rgba(59, 130, 246, 0.72)',
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            type: 'line',
            label: 'Cohort Default Rate (%)',
            data: byMonth.map((r) => +r.defaultRate.toFixed(2)),
            borderColor: COLORS.amber,
            backgroundColor: COLORS.amber,
            tension: 0.3,
            pointRadius: 3,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, els) => {
          if (els.length > 0) {
            const m = byMonth[els[0].index].key;
            document.getElementById('flt-start-month').value = m;
            document.getElementById('flt-end-month').value = m;
            state.filters.startMonth = m;
            state.filters.endMonth = m;
            refreshAll();
          }
        },
        scales: {
          y: { title: { display: true, text: 'Disbursed ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Default Rate (%)' } },
        },
      },
    });

    // 2. Product Exposure & Net Spread
    const byProd = groupLoans(loans, 'p').sort((a, b) => b.prin - a.prin);
    renderChart('chart-ov-product', {
      type: 'bar',
      data: {
        labels: byProd.map((r) => r.key),
        datasets: [
          {
            label: 'Disbursed ($M)',
            data: byProd.map((r) => +(r.prin / 1e6).toFixed(2)),
            backgroundColor: 'rgba(16, 185, 129, 0.75)',
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            type: 'line',
            label: 'PAR 30 (%)',
            data: byProd.map((r) => +r.par30.toFixed(2)),
            borderColor: COLORS.rose,
            backgroundColor: COLORS.rose,
            tension: 0.25,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, els) => {
          if (els.length > 0) {
            const prod = byProd[els[0].index].key;
            state.filters.product = state.filters.product === prod ? 'ALL' : prod;
            document.getElementById('flt-product').value = state.filters.product;
            refreshAll();
          }
        },
        scales: {
          y: { title: { display: true, text: 'Disbursed ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'PAR 30 (%)' } },
        },
      },
    });

    // 3. Delinquency Buckets
    renderChart('chart-ov-buckets', {
      type: 'bar',
      data: {
        labels: BUCKET_ORDER,
        datasets: [
          {
            label: 'Loan Count',
            data: k.bCounts,
            backgroundColor: [COLORS.slate, COLORS.emerald, COLORS.cyan, COLORS.amber, COLORS.orange, COLORS.rose],
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            label: 'Open Principal ($M)',
            data: k.bBals.map((v) => +(v / 1e6).toFixed(2)),
            backgroundColor: 'rgba(148, 163, 184, 0.35)',
            borderRadius: 4,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Loans' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Open Principal ($M)' } },
        },
      },
    });

    // 4. Regional Capital & PAR 30
    const byReg = groupLoans(loans, 'r').sort((a, b) => b.prin - a.prin);
    renderChart('chart-ov-region', {
      type: 'bar',
      data: {
        labels: byReg.map((r) => r.key),
        datasets: [
          {
            label: 'Disbursed ($M)',
            data: byReg.map((r) => +(r.prin / 1e6).toFixed(2)),
            backgroundColor: 'rgba(59, 130, 246, 0.72)',
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            label: 'Open Principal ($M)',
            data: byReg.map((r) => +(r.open_p / 1e6).toFixed(2)),
            backgroundColor: 'rgba(16, 185, 129, 0.72)',
            borderRadius: 4,
            yAxisID: 'y',
          },
          {
            type: 'line',
            label: 'PAR 30 (%)',
            data: byReg.map((r) => +r.par30.toFixed(2)),
            borderColor: COLORS.amber,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Amount ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'PAR 30 (%)' } },
        },
      },
    });

    // Product Scorecard Table
    const rows = byProd.map((r) => ({
      product: r.key,
      loans: r.n,
      disbursed: r.prin,
      open_principal: r.open_p,
      wair: r.wair,
      coll_eff: r.collEff,
      default_rate: r.defaultRate,
      par30: r.par30,
      par90: r.par90,
      rec_rate: r.recRate,
      net_spread: r.netSpread,
    }));
    state.currentProductRows = rows;
    renderSortableTable(
      'table-product-scorecard',
      [
        { key: 'product', label: 'Loan Product' },
        { key: 'loans', label: 'Loans', num: true, fmt: fmtInt },
        { key: 'disbursed', label: 'Disbursed', num: true, fmt: fmtUsdCompact },
        { key: 'open_principal', label: 'Open Principal', num: true, fmt: fmtUsdCompact },
        { key: 'wair', label: 'WAIR', num: true, fmt: (v) => fmtPct(v) },
        { key: 'coll_eff', label: 'Coll. Eff.', num: true, fmt: (v) => fmtPct(v) },
        { key: 'default_rate', label: 'Default %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'par30', label: 'PAR 30 %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'par90', label: 'PAR 90 %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'rec_rate', label: 'Recovery %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'net_spread', label: 'Realized Net Spread', num: true, fmt: (v) => `${v >= 0 ? '+' : ''}${v.toFixed(2)}%` },
      ],
      rows,
      'search-product-table'
    );
  }

  function renderApplicationsTab(apps, k) {
    // 1. Application Funnel
    renderChart('chart-app-funnel', {
      type: 'bar',
      data: {
        labels: ['Submitted Applications', 'Approved Offers', 'Disbursed Loans', 'Rejected Applications', 'Withdrawn Offers'],
        datasets: [
          {
            label: 'Count',
            data: [k.nApps, k.nApproved, k.nAppDisb, k.nRejected, k.nWithdrawn],
            backgroundColor: [COLORS.blue, COLORS.emerald, COLORS.cyan, COLORS.rose, COLORS.amber],
            borderRadius: 5,
          },
        ],
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
      },
    });

    // 2. Monthly Application Approval Trend (from filtered apps cube)
    const mMap = new Map();
    for (const a of apps) {
      if (!mMap.has(a.m)) {
        mMap.set(a.m, { month: a.m, apps: 0, approved: 0, rejected: 0, withdrawn: 0, disbursed: 0, req: 0, disb_amt: 0 });
      }
      const g = mMap.get(a.m);
      g.apps += a.apps;
      g.approved += a.app;
      g.rejected += a.rej;
      g.withdrawn += a.wdr;
      g.disbursed += a.disb;
      g.req += a.req;
      g.disb_amt += a.damt;
    }
    const mRows = Array.from(mMap.values())
      .sort((a, b) => a.month.localeCompare(b.month))
      .map((r) => ({
        ...r,
        approval_rate: r.apps > 0 ? (r.approved / r.apps) * 100 : 0,
        pull_through: r.approved > 0 ? (r.disbursed / r.approved) * 100 : 0,
      }));
    state.currentAppMonthlyRows = mRows;

    renderChart('chart-app-monthly', {
      type: 'bar',
      data: {
        labels: mRows.map((r) => r.month),
        datasets: [
          { label: 'Submitted Apps', data: mRows.map((r) => r.apps), backgroundColor: 'rgba(59, 130, 246, 0.55)', yAxisID: 'y' },
          { label: 'Funded Loans', data: mRows.map((r) => r.disbursed), backgroundColor: 'rgba(16, 185, 129, 0.75)', yAxisID: 'y' },
          {
            type: 'line',
            label: 'Approval Rate (%)',
            data: mRows.map((r) => +r.approval_rate.toFixed(2)),
            borderColor: COLORS.amber,
            tension: 0.25,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Applications / Loans' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, min: 55, max: 85, title: { display: true, text: 'Approval Rate (%)' } },
        },
      },
    });

    // 3. Rejection Reasons
    const rej = state.data.segments.rejection_reasons;
    renderChart('chart-app-rejections', {
      type: 'bar',
      data: {
        labels: rej.map((r) => r.rejection_reason),
        datasets: [
          {
            label: 'Rejected Applications',
            data: rej.map((r) => r.count),
            backgroundColor: COLORS.rose,
            borderRadius: 4,
          },
        ],
      },
      options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } },
    });

    // 4. Origination Channels
    const ch = state.data.segments.application_channels;
    renderChart('chart-app-channels', {
      type: 'bar',
      data: {
        labels: ch.map((r) => r.application_channel),
        datasets: [
          { label: 'Applications', data: ch.map((r) => r.apps), backgroundColor: 'rgba(59, 130, 246, 0.7)', yAxisID: 'y' },
          {
            type: 'line',
            label: 'Approval Rate (%)',
            data: ch.map((r) => r.approval_rate_pct),
            borderColor: COLORS.emerald,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Applications' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, min: 50, max: 85, title: { display: true, text: 'Approval (%)' } },
        },
      },
    });

    renderSortableTable(
      'table-app-monthly',
      [
        { key: 'month', label: 'Month' },
        { key: 'apps', label: 'Applications', num: true, fmt: fmtInt },
        { key: 'approved', label: 'Approved', num: true, fmt: fmtInt },
        { key: 'rejected', label: 'Rejected', num: true, fmt: fmtInt },
        { key: 'withdrawn', label: 'Withdrawn', num: true, fmt: fmtInt },
        { key: 'disbursed', label: 'Funded', num: true, fmt: fmtInt },
        { key: 'approval_rate', label: 'Approval %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'pull_through', label: 'Pull-Through %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'disb_amt', label: 'Disbursed Amount', num: true, fmt: fmtUsdCompact },
      ],
      mRows,
      'search-app-table'
    );
  }

  function renderRepaymentsTab(loans) {
    const repM = state.data.trends.monthly_repayments;
    state.currentRepMonthlyRows = repM;

    renderChart('chart-rep-monthly', {
      type: 'bar',
      data: {
        labels: repM.map((r) => r.calendar_month),
        datasets: [
          { label: 'Scheduled Due ($M)', data: repM.map((r) => +(r.total_scheduled_due / 1e6).toFixed(2)), backgroundColor: 'rgba(148, 163, 184, 0.45)', yAxisID: 'y' },
          { label: 'Regular Collected ($M)', data: repM.map((r) => +(r.regular_installment_collected / 1e6).toFixed(2)), backgroundColor: 'rgba(16, 185, 129, 0.78)', yAxisID: 'y' },
          {
            type: 'line',
            label: 'Collection Ratio (%)',
            data: repM.map((r) => r.cash_collection_ratio_pct),
            borderColor: COLORS.amber,
            tension: 0.25,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Amount ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, min: 70, max: 105, title: { display: true, text: 'Collection %' } },
        },
      },
    });

    renderChart('chart-rep-composition', {
      type: 'bar',
      data: {
        labels: repM.map((r) => r.calendar_month),
        datasets: [
          { label: 'Principal ($M)', data: repM.map((r) => +(r.principal_collected / 1e6).toFixed(2)), backgroundColor: COLORS.blue, stack: 's' },
          { label: 'Interest ($M)', data: repM.map((r) => +(r.interest_collected / 1e6).toFixed(2)), backgroundColor: COLORS.emerald, stack: 's' },
          { label: 'Recoveries ($M)', data: repM.map((r) => +(r.recoveries_collected / 1e6).toFixed(2)), backgroundColor: COLORS.amber, stack: 's' },
          { label: 'Late Fees ($M)', data: repM.map((r) => +(r.late_fees_collected / 1e6).toFixed(3)), backgroundColor: COLORS.rose, stack: 's' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: 'Cash Collected ($M)' } } },
      },
    });

    const pCh = state.data.segments.payment_channels;
    renderChart('chart-rep-channels', {
      type: 'bar',
      data: {
        labels: pCh.map((r) => r.payment_channel),
        datasets: [
          { label: 'Total Cash ($M)', data: pCh.map((r) => +(r.total_paid / 1e6).toFixed(2)), backgroundColor: COLORS.cyan, yAxisID: 'y' },
          { type: 'line', label: 'Avg Days Late', data: pCh.map((r) => r.avg_days_late), borderColor: COLORS.rose, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Cash ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Avg Days Late' } },
        },
      },
    });

    const tiers = groupLoans(loans, 't');
    const tierOrder = ['Super-Prime', 'Prime', 'Near-Prime', 'Subprime'];
    tiers.sort((a, b) => tierOrder.indexOf(a.key) - tierOrder.indexOf(b.key));
    renderChart('chart-rep-tier', {
      type: 'bar',
      data: {
        labels: tiers.map((r) => r.key),
        datasets: [
          { label: 'Collection Efficiency (%)', data: tiers.map((r) => +r.collEff.toFixed(2)), backgroundColor: COLORS.emerald, yAxisID: 'y' },
          { label: 'Default Rate (%)', data: tiers.map((r) => +r.defaultRate.toFixed(2)), backgroundColor: COLORS.rose, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { min: 60, max: 100, title: { display: true, text: 'Collection Eff (%)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Default Rate (%)' } },
        },
      },
    });

    renderSortableTable(
      'table-rep-monthly',
      [
        { key: 'calendar_month', label: 'Month' },
        { key: 'installments_due', label: 'Inst. Due', num: true, fmt: fmtInt },
        { key: 'total_scheduled_due', label: 'Scheduled Due', num: true, fmt: fmtUsdCompact },
        { key: 'total_cash_collected', label: 'Total Cash', num: true, fmt: fmtUsdCompact },
        { key: 'regular_installment_collected', label: 'Regular Coll.', num: true, fmt: fmtUsdCompact },
        { key: 'prepayments_collected', label: 'Prepayments', num: true, fmt: fmtUsdCompact },
        { key: 'recoveries_collected', label: 'Recoveries', num: true, fmt: fmtUsdCompact },
        { key: 'cash_collection_ratio_pct', label: 'Coll. Ratio %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_days_late', label: 'Avg Days Late', num: true, fmt: (v) => Number(v).toFixed(2) },
      ],
      repM,
      'search-rep-table'
    );
  }

  function renderDelinquencyTab(loans) {
    const byProd = groupLoans(loans, 'p').sort((a, b) => b.par30 - a.par30);
    renderChart('chart-del-par', {
      type: 'bar',
      data: {
        labels: byProd.map((r) => r.key),
        datasets: [
          { label: 'PAR 30 (%)', data: byProd.map((r) => +r.par30.toFixed(2)), backgroundColor: COLORS.amber },
          { label: 'PAR 60 (%)', data: byProd.map((r) => +r.par60.toFixed(2)), backgroundColor: COLORS.orange },
          { label: 'PAR 90 (%)', data: byProd.map((r) => +r.par90.toFixed(2)), backgroundColor: COLORS.rose },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'PAR (%)' } } } },
    });

    renderTenureChart();

    const rec = state.data.deep_dive.recovery_by_product;
    renderChart('chart-del-recovery', {
      type: 'bar',
      data: {
        labels: rec.map((r) => `${r.product_name} (${r.is_secured ? 'Secured' : 'Unsecured'})`),
        datasets: [
          { label: 'Recovery Rate (%)', data: rec.map((r) => r.recovery_rate_pct), backgroundColor: rec.map((r) => (r.is_secured ? COLORS.emerald : COLORS.blue)), borderRadius: 4 },
        ],
      },
      options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { title: { display: true, text: 'Recovery Rate on EAD (%)' } } } },
    });

    const dti = state.data.deep_dive.dti_stress_matrix;
    const bands = [...new Set(dti.map((r) => r.dti_band))];
    const tierOrder = ['Super-Prime', 'Prime', 'Near-Prime', 'Subprime'];
    const tierColors = { 'Super-Prime': COLORS.emerald, Prime: COLORS.blue, 'Near-Prime': COLORS.amber, Subprime: COLORS.rose };
    renderChart('chart-del-dti', {
      type: 'bar',
      data: {
        labels: bands,
        datasets: tierOrder.map((t) => ({
          label: t,
          data: bands.map((b) => {
            const hit = dti.find((r) => r.credit_tier === t && r.dti_band === b);
            return hit ? hit.default_rate_pct : 0;
          }),
          backgroundColor: tierColors[t],
        })),
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Default Rate (%)' } } } },
    });

    const wl = state.data.deep_dive.pre_default_watchlist_summary;
    state.currentWatchlistRows = wl;
    renderSortableTable(
      'table-watchlist',
      [
        { key: 'product_name', label: 'Product' },
        { key: 'credit_tier', label: 'Credit Tier' },
        { key: 'loans_60_89_dpd', label: 'Loans (60–89 DPD)', num: true, fmt: fmtInt },
        { key: 'open_principal', label: 'Open Principal at Risk', num: true, fmt: fmtUsdFull },
        { key: 'avg_dti', label: 'Avg DTI %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_dpd', label: 'Avg DPD', num: true, fmt: (v) => Number(v).toFixed(1) },
        { key: 'share_of_60_89_pool_pct', label: 'Share of 60–89 Pool %', num: true, fmt: (v) => fmtPct(v) },
      ],
      wl,
      'search-watchlist-table'
    );
  }

  function renderTenureChart() {
    const ten = state.data.deep_dive.tenure_analysis;
    if (state.tenureMode === 'aggregate') {
      const agg = ten.aggregate;
      renderChart('chart-del-tenure', {
        type: 'line',
        data: {
          labels: agg.map((r) => `${r.tenure_months}m`),
          datasets: [
            { label: '30+ DPD Loan Rate (%)', data: agg.map((r) => r.dpd30_rate_pct), borderColor: COLORS.amber, backgroundColor: COLORS.amber, tension: 0.2 },
            { label: '90+ DPD Default Rate (%)', data: agg.map((r) => r.default_rate_pct), borderColor: COLORS.rose, backgroundColor: COLORS.rose, tension: 0.2 },
          ],
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Share of Funded Loans (%)' } } } },
      });
    } else {
      const byP = ten.by_product;
      const tenures = [12, 24, 36, 48, 60];
      const products = [...new Set(byP.map((r) => r.product_name))];
      const pal = [COLORS.emerald, COLORS.blue, COLORS.amber, COLORS.rose, COLORS.violet, COLORS.cyan];
      renderChart('chart-del-tenure', {
        type: 'line',
        data: {
          labels: tenures.map((t) => `${t}m`),
          datasets: products.map((p, idx) => ({
            label: p,
            data: tenures.map((tm) => {
              const hit = byP.find((r) => r.product_name === p && r.tenure_months === tm);
              return hit ? hit.default_rate_pct : null;
            }),
            borderColor: pal[idx % pal.length],
            spanGaps: false,
            tension: 0.2,
          })),
        },
        options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Within-Product Default (%)' } } } },
      });
    }
  }

  function renderVintageTab() {
    const dd = state.data.deep_dive;

    // 1. Quarterly Vintage Curves
    const qCurves = dd.vintage_quarterly_curves;
    const quarters = [...new Set(qCurves.map((r) => r.origination_quarter))];
    const maxMob = Math.max(...qCurves.map((r) => r.mob));
    const mobs = Array.from({ length: maxMob }, (_, i) => i + 1);
    const pal = [COLORS.cyan, COLORS.blue, COLORS.rose, COLORS.amber, COLORS.emerald, COLORS.violet];
    renderChart('chart-vin-curves', {
      type: 'line',
      data: {
        labels: mobs.map((m) => `MOB ${m}`),
        datasets: quarters.map((q, i) => ({
          label: q,
          data: mobs.map((m) => {
            const hit = qCurves.find((r) => r.origination_quarter === q && r.mob === m);
            return hit ? hit.cum_default_rate_pct : null;
          }),
          borderColor: pal[i % pal.length],
          borderWidth: q.startsWith('2024Q3') || q.startsWith('2024Q4') ? 3 : 2,
          tension: 0.2,
        })),
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Cumulative Default (%)' } } } },
    });

    // 2. Time-to-Default Hazard Curve
    const haz = dd.time_to_default_hazard;
    renderChart('chart-vin-hazard', {
      type: 'bar',
      data: {
        labels: haz.map((r) => `MOB ${r.mob}`),
        datasets: [
          { label: 'Default Onsets', data: haz.map((r) => r.default_onsets), backgroundColor: 'rgba(239, 68, 68, 0.72)', yAxisID: 'y' },
          { type: 'line', label: 'Cumulative Share (%)', data: haz.map((r) => r.cum_share_pct), borderColor: COLORS.emerald, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Loans First Missed' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, max: 100, title: { display: true, text: 'Cum. Share (%)' } },
        },
      },
    });

    // 3. 50-pt Credit Score Band Cliff
    const sb = state.data.segments.score_bands;
    renderChart('chart-vin-scoreband', {
      type: 'bar',
      data: {
        labels: sb.map((r) => r.score_band),
        datasets: [
          { label: 'Default Rate (%)', data: sb.map((r) => r.default_rate_pct), backgroundColor: COLORS.rose, yAxisID: 'y' },
          { type: 'line', label: 'Avg APR (%)', data: sb.map((r) => r.avg_apr_pct), borderColor: COLORS.amber, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Default Rate (%)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Contract APR (%)' } },
        },
      },
    });

    // 4. Risk Grade Calibration
    const gr = dd.risk_grade_calibration;
    renderChart('chart-vin-grade', {
      type: 'bar',
      data: {
        labels: gr.map((r) => `Grade ${r.internal_risk_grade}`),
        datasets: [
          { label: 'Realized Default (%)', data: gr.map((r) => r.realized_default_pct), backgroundColor: COLORS.rose },
          { label: 'Avg Predicted PD (%)', data: gr.map((r) => r.avg_predicted_pd_pct), backgroundColor: COLORS.blue },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Rate (%)' } } } },
    });

    // 5. Employment Category Default & PAR 30
    const emp = state.data.segments.employment_categories;
    renderChart('chart-vin-emp', {
      type: 'bar',
      data: {
        labels: emp.map((r) => r.employment_category),
        datasets: [
          { label: 'Default Rate (%)', data: emp.map((r) => r.default_rate_pct), backgroundColor: COLORS.rose },
          { label: 'PAR 30 (%)', data: emp.map((r) => r.par30_pct), backgroundColor: COLORS.amber },
        ],
      },
      options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false },
    });

    // 6. Monthly Vintage Matrix Table
    const vm = dd.vintage_monthly_matrix;
    state.currentVintageRows = vm;
    const fmtMob = (v) => (v == null ? '—' : `${Number(v).toFixed(2)}%`);
    renderSortableTable(
      'table-vintage-matrix',
      [
        { key: 'Origination Cohort', label: 'Cohort' },
        { key: 'Loans', label: 'Loans', num: true, fmt: fmtInt },
        { key: 'Max MOB', label: 'Max MOB', num: true, fmt: fmtInt },
        { key: 'MOB 03', label: 'MOB 03', num: true, fmt: fmtMob },
        { key: 'MOB 06', label: 'MOB 06', num: true, fmt: fmtMob },
        { key: 'MOB 09', label: 'MOB 09', num: true, fmt: fmtMob },
        { key: 'MOB 12', label: 'MOB 12', num: true, fmt: fmtMob },
        { key: 'MOB 15', label: 'MOB 15', num: true, fmt: fmtMob },
        { key: 'MOB 18', label: 'MOB 18', num: true, fmt: fmtMob },
      ],
      vm,
      null
    );
  }

  function renderInsightsTab() {
    const insData = state.data.insights;
    const renderCards = (query = '') => {
      const q = query.trim().toLowerCase();
      const filtered = insData.findings.filter(
        (f) => !q || f.title.toLowerCase().includes(q) || f.trend.toLowerCase().includes(q) || f.action.toLowerCase().includes(q)
      );
      document.getElementById('insights-grid').innerHTML = filtered
        .map(
          (f) => `
        <article class="insight-card">
          <div class="insight-head">
            <h3 class="insight-title">${esc(f.title)}</h3>
            <span class="tag tag-blue">${esc(f.sql_ref || 'Audited')}</span>
          </div>
          <div class="insight-row"><strong>Observed Trend:</strong> ${esc(f.trend)}</div>
          <div class="insight-row"><strong>Supporting Figures:</strong> ${esc(f.figures)}</div>
          <div class="insight-row"><strong>Financial Interpretation:</strong> ${esc(f.interpretation)}</div>
          <div class="insight-row"><strong>Recommended Action:</strong> ${esc(f.action)}</div>
          <div class="insight-row"><strong>Monitoring KPI:</strong> <span class="tag tag-green">${esc(f.kpi)}</span></div>
        </article>`
        )
        .join('');
    };
    renderCards();
    document.getElementById('search-insights').addEventListener('input', (e) => renderCards(e.target.value));

    // SQL Catalog Table
    const sqlRows = insData.sql_catalog;
    renderSortableTable(
      'table-sql-catalog',
      [
        { key: 'query_id', label: 'ID' },
        { key: 'title', label: 'Analytical Query Title' },
        { key: 'row_count', label: 'Rows', num: true, fmt: fmtInt },
        { key: 'execution_ms', label: 'Exec ms', num: true, fmt: (v) => `${Number(v).toFixed(1)}` },
        { key: 'business_question', label: 'Business Question' },
      ],
      sqlRows,
      'search-sql-table',
      (row) => {
        const cols = row.columns || [];
        const sample = row.sample_rows || [];
        const tblHtml =
          sample.length > 0
            ? `<div class="table-scroll" style="margin-top:12px;"><table class="data-table"><thead><tr>${cols
                .map((c) => `<th>${esc(c)}</th>`)
                .join('')}</tr></thead><tbody>${sample
                .map((sr) => `<tr>${cols.map((c) => `<td>${esc(sr[c] ?? '—')}</td>`).join('')}</tr>`)
                .join('')}</tbody></table></div>`
            : '';
        openModal(
          `${row.query_id}: ${row.title}`,
          `<p><strong>Business Question:</strong> ${esc(row.business_question)}</p>
           <p><strong>Methodology:</strong> ${esc(row.explanation)}</p>
           <p><strong>Interpretation:</strong> ${esc(row.expected_interpretation)}</p>
           ${tblHtml}`
        );
      }
    );

    // Data Quality Summary & Figures
    const dq = insData.data_quality_audit;
    if (dq && dq.tables) {
      const items = Object.entries(dq.tables)
        .map(([tbl, stats]) => `<tr><td><code>${esc(tbl)}</code></td><td class="num">${fmtInt(stats.raw_rows)}</td><td class="num">${fmtInt(stats.clean_rows)}</td><td class="num">${fmtInt(stats.duplicates_removed || 0)}</td></tr>`)
        .join('');
      document.getElementById('dq-summary-box').innerHTML = `
        <div class="table-scroll"><table class="data-table"><thead><tr><th>Table</th><th class="num">Raw Rows</th><th class="num">Clean Rows</th><th class="num">Duplicates Removed</th></tr></thead><tbody>${items}</tbody></table></div>`;
    }

    const figs = state.data.metadata.figures || [];
    document.getElementById('figures-gallery').innerHTML = figs
      .map(
        (f) => `
      <div class="figure-card">
        <img src="./figures/${esc(f.filename)}" alt="${esc(f.label)}" loading="lazy" />
        <div class="figure-caption">${esc(f.label)}</div>
      </div>`
      )
      .join('');
  }

  // Generic Searchable + Sortable Table Renderer
  function renderSortableTable(containerId, columns, rows, searchInputId, onRowClick = null) {
    const container = document.getElementById(containerId);
    if (!container) return;

    const render = () => {
      const q = searchInputId ? (document.getElementById(searchInputId)?.value || '').trim().toLowerCase() : '';
      let filtered = q
        ? rows.filter((r) => columns.some((c) => String(r[c.key] ?? '').toLowerCase().includes(q)))
        : [...rows];

      const sort = state.tableSorts[containerId];
      if (sort) {
        filtered.sort((a, b) => {
          const av = a[sort.key];
          const bv = b[sort.key];
          if (av == null && bv == null) return 0;
          if (av == null) return 1;
          if (bv == null) return -1;
          if (typeof av === 'number' && typeof bv === 'number') return sort.asc ? av - bv : bv - av;
          return sort.asc ? String(av).localeCompare(String(bv)) : String(bv).localeCompare(String(av));
        });
      }

      const ths = columns
        .map((c) => {
          const arrow = sort && sort.key === c.key ? (sort.asc ? ' ▲' : ' ▼') : '';
          return `<th class="${c.num ? 'num' : ''}" data-col="${esc(c.key)}">${esc(c.label)}${arrow}</th>`;
        })
        .join('');

      const trs = filtered
        .map((r, idx) => {
          const tds = columns
            .map((c) => {
              const raw = r[c.key];
              const txt = c.fmt ? c.fmt(raw) : raw ?? '—';
              return `<td class="${c.num ? 'num' : ''}">${esc(txt)}</td>`;
            })
            .join('');
          return `<tr data-ridx="${idx}" ${onRowClick ? 'style="cursor:pointer"' : ''}>${tds}</tr>`;
        })
        .join('');

      container.innerHTML = `<table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>`;

      container.querySelectorAll('thead th').forEach((th) => {
        th.addEventListener('click', () => {
          const key = th.dataset.col;
          const prev = state.tableSorts[containerId];
          state.tableSorts[containerId] = { key, asc: prev && prev.key === key ? !prev.asc : false };
          render();
        });
      });

      if (onRowClick) {
        container.querySelectorAll('tbody tr').forEach((tr) => {
          tr.addEventListener('click', () => onRowClick(filtered[Number(tr.dataset.ridx)]));
        });
      }
    };

    render();
    if (searchInputId) {
      const inp = document.getElementById(searchInputId);
      if (inp && !inp.dataset.bound) {
        inp.dataset.bound = '1';
        inp.addEventListener('input', render);
      }
    }
  }

  function downloadFile(filename, content, mime = 'text/csv;charset=utf-8;') {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function toCSV(rows) {
    if (!rows || rows.length === 0) return '';
    const keys = Object.keys(rows[0]);
    const escCsv = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    return [keys.join(','), ...rows.map((r) => keys.map((k) => escCsv(r[k])).join(','))].join('\n');
  }

  function openModal(title, html) {
    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = html;
    document.getElementById('modal-backdrop').classList.add('open');
  }

  function refreshAll() {
    const { loans, apps } = filterCubes();
    const k = aggregateFilteredKPIs(loans, apps);
    state.currentKPIs = k;
    renderKPIStrip(k);
    renderOverviewChartsAndTable(loans, k);
    renderApplicationsTab(apps, k);
    renderRepaymentsTab(loans);
    renderDelinquencyTab(loans);
  }

  function bindEvents() {
    // Tabs
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
        btn.classList.add('active');
        state.activeTab = btn.dataset.tab;
        document.getElementById(`panel-${state.activeTab}`).classList.add('active');
      });
    });

    // Filters
    const bindSelect = (id, key) => {
      document.getElementById(id).addEventListener('change', (e) => {
        state.filters[key] = e.target.value;
        if (state.filters.startMonth > state.filters.endMonth) {
          state.filters.endMonth = state.filters.startMonth;
          document.getElementById('flt-end-month').value = state.filters.endMonth;
        }
        refreshAll();
      });
    };
    bindSelect('flt-start-month', 'startMonth');
    bindSelect('flt-end-month', 'endMonth');
    bindSelect('flt-product', 'product');
    bindSelect('flt-tier', 'tier');
    bindSelect('flt-region', 'region');

    document.getElementById('btn-reset-filters').addEventListener('click', () => {
      const months = state.data.metadata.filters.months;
      state.filters = {
        startMonth: months[0],
        endMonth: months[months.length - 1],
        product: 'ALL',
        tier: 'ALL',
        region: 'ALL',
      };
      document.getElementById('flt-start-month').value = state.filters.startMonth;
      document.getElementById('flt-end-month').value = state.filters.endMonth;
      document.getElementById('flt-product').value = 'ALL';
      document.getElementById('flt-tier').value = 'ALL';
      document.getElementById('flt-region').value = 'ALL';
      refreshAll();
    });

    // Tenure segmented control
    document.querySelectorAll('#seg-tenure-mode .seg-btn').forEach((b) => {
      b.addEventListener('click', () => {
        document.querySelectorAll('#seg-tenure-mode .seg-btn').forEach((x) => x.classList.remove('active'));
        b.classList.add('active');
        state.tenureMode = b.dataset.mode;
        renderTenureChart();
      });
    });

    // Export dropdown
    const dd = document.getElementById('export-dropdown');
    document.getElementById('btn-export-toggle').addEventListener('click', (e) => {
      e.stopPropagation();
      dd.classList.toggle('open');
    });
    document.addEventListener('click', () => dd.classList.remove('open'));

    document.querySelectorAll('[data-export]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const type = btn.dataset.export;
        if (type === 'kpi-csv') {
          downloadFile('credscope_filtered_kpis.csv', toCSV([{ ...state.filters, ...state.currentKPIs }]));
        } else if (type === 'product-csv') {
          downloadFile('credscope_product_scorecard.csv', toCSV(state.currentProductRows));
        } else if (type === 'vintage-csv') {
          downloadFile('credscope_vintage_matrix.csv', toCSV(state.currentVintageRows));
        } else if (type === 'exec-md') {
          downloadFile('CredScope_Executive_BI_Report.md', state.data.insights.executive_report_md, 'text/markdown;charset=utf-8;');
        } else if (type === 'defs-md') {
          downloadFile('CredScope_Metric_Definitions.md', state.data.insights.metric_definitions_md, 'text/markdown;charset=utf-8;');
        }
      });
    });

    document.querySelectorAll('[data-table-csv]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const k = btn.dataset.tableCsv;
        if (k === 'product') downloadFile('credscope_product_scorecard.csv', toCSV(state.currentProductRows));
        if (k === 'app-monthly') downloadFile('credscope_monthly_applications.csv', toCSV(state.currentAppMonthlyRows));
        if (k === 'rep-monthly') downloadFile('credscope_monthly_repayments.csv', toCSV(state.currentRepMonthlyRows));
        if (k === 'watchlist') downloadFile('credscope_pre_default_watchlist.csv', toCSV(state.currentWatchlistRows));
        if (k === 'vintage') downloadFile('credscope_vintage_matrix.csv', toCSV(state.currentVintageRows));
      });
    });

    // Metric Glossary & KPI help buttons
    const showGlossary = (highlightKey = null) => {
      const defs = state.data.metadata.metric_definitions;
      const html = Object.entries(defs)
        .map(
          ([k, d]) => `
        <div style="padding:10px 12px; margin-bottom:8px; border-radius:8px; border:1px solid ${
          k === highlightKey ? 'var(--accent)' : 'var(--border-subtle)'
        }; background:${k === highlightKey ? 'var(--accent-soft)' : 'rgba(15,23,42,0.6)'}">
          <div style="font-weight:700; color:#fff;">${esc(d.name)}</div>
          <div style="font-size:12px; color:#cbd5e1; margin-top:3px;">${esc(d.formula)}</div>
          <div style="font-size:11.5px; color:#94a3b8; margin-top:3px;">${esc(d.notes)}</div>
        </div>`
        )
        .join('');
      openModal('Canonical Metric Definitions & Governance', html);
    };

    document.getElementById('btn-glossary').addEventListener('click', () => showGlossary(null));
    document.getElementById('kpi-strip').addEventListener('click', (e) => {
      const help = e.target.closest('.kpi-help');
      if (help) showGlossary(help.dataset.metric);
    });

    document.getElementById('modal-close').addEventListener('click', () => {
      document.getElementById('modal-backdrop').classList.remove('open');
    });
    document.getElementById('modal-backdrop').addEventListener('click', (e) => {
      if (e.target.id === 'modal-backdrop') e.target.classList.remove('open');
    });
  }

  async function init() {
    try {
      await loadAllData();
      const meta = state.data.metadata;
      document.getElementById('pill-asof').textContent = `As-Of: ${meta.as_of_date}`;
      document.getElementById('pill-built').textContent = `Snapshot Built: ${meta.built_at_utc}`;
      document.getElementById('footer-meta').textContent = `Portfolio As-Of ${meta.as_of_date} • Built ${meta.built_at_utc} • 100% Synthetic Dataset`;
      populateFilters();
      bindEvents();
      refreshAll();
      renderVintageTab();
      renderInsightsTab();
    } catch (err) {
      document.querySelector('main.container').innerHTML = `<div class="callout callout-warn"><strong>Failed to load static snapshot:</strong> ${esc(err.message)}</div>`;
      console.error(err);
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
