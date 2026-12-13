const habitChartInstances = new Map();
let activePeriod = 'week';

document.addEventListener('DOMContentLoaded', () => {
  if (document.getElementById('habitDistributionChart')) initAnalyticsPage();
});

function initAnalyticsPage() {
  document.querySelectorAll('.period-btn').forEach((button) => {
    button.addEventListener('click', () => {
      document.querySelectorAll('.period-btn').forEach((item) => item.classList.remove('active'));
      button.classList.add('active');
      activePeriod = button.dataset.period;
      loadAnalyticsData(activePeriod);
    });
  });
  loadAnalyticsData(activePeriod);
}

async function loadAnalyticsData(period) {
  try {
    const response = await fetch(`/api/analytics?period=${encodeURIComponent(period)}`);
    if (!response.ok) throw new Error(`Analytics request failed: ${response.status}`);
    const data = await response.json();
    renderOverview(data);
    renderConstruction(data);
    renderDestruction(data);
    renderIndividualCards(data.individual || []);
  } catch (error) {
    console.error('Unable to render analytics:', error);
  }
}

function bounded(value) {
  const number = Number(value);
  return Number.isFinite(number) ? Math.min(100, Math.max(0, number)) : 0;
}

function destroyChart(id) {
  if (habitChartInstances.has(id)) {
    habitChartInstances.get(id).destroy();
    habitChartInstances.delete(id);
  }
}

function chartColors() {
  const styles = getComputedStyle(document.documentElement);
  return {
    orange: styles.getPropertyValue('--accent-amber').trim() || '#ff6f1f',
    cream: styles.getPropertyValue('--warm-cream').trim() || '#f3ebdd',
    teal: styles.getPropertyValue('--muted-teal').trim() || '#24534b',
    text: styles.getPropertyValue('--text-muted').trim() || '#a8b9ad',
    grid: 'rgba(168, 185, 173, 0.14)',
  };
}

function makeChart(id, config) {
  const canvas = document.getElementById(id);
  if (!canvas || typeof Chart === 'undefined') return;
  destroyChart(id);
  habitChartInstances.set(id, new Chart(canvas, config));
}

function renderOverview(data) {
  const overview = data.overview || {};
  setText('overview-active', overview.active_habits ?? 0);
  setText('overview-construction', overview.construction_count ?? 0);
  setText('overview-destruction', overview.destruction_count ?? 0);
  setText('overview-achievement', `${bounded(overview.overall_achievement).toFixed(1).replace(/\.0$/, '')}%`);
  setText('overview-improving', overview.improving_habits ?? 0);
  setText('overview-consistency', `${bounded(overview.weekly_consistency).toFixed(0)}%`);

  const colors = chartColors();
  makeChart('habitDistributionChart', {
    type: 'doughnut',
    data: {
      labels: ['Construction', 'Destruction'],
      datasets: [{
        data: [overview.construction_count ?? 0, overview.destruction_count ?? 0],
        backgroundColor: [colors.teal, colors.orange],
        borderColor: '#082522',
        borderWidth: 4,
        hoverOffset: 5,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '68%',
      plugins: {
        legend: {
          position: 'bottom',
          labels: { color: colors.text, usePointStyle: true, pointStyle: 'circle', padding: 18 },
        },
        tooltip: tooltipOptions(),
      },
    },
  });
}

function renderConstruction(data) {
  const construction = data.construction || {};
  setText('construction-average', `${bounded(construction.average_achievement).toFixed(1).replace(/\.0$/, '')}%`);
  setText('construction-active', construction.active ?? 0);
  setText('construction-completed', construction.completed ?? 0);

  const habits = (construction.habits || []).sort((a, b) => b.achievement - a.achievement);
  const colors = chartColors();
  makeChart('constructionBarChart', {
    type: 'bar',
    data: {
      labels: habits.map((habit) => habit.name),
      datasets: [{
        label: 'Achievement',
        data: habits.map((habit) => bounded(habit.achievement)),
        backgroundColor: 'rgba(36, 83, 75, 0.92)',
        borderColor: colors.cream,
        borderWidth: 1,
        borderRadius: 5,
        barThickness: 18,
      }],
    },
    options: horizontalBarOptions(colors),
  });

  makeChart('constructionChart', {
    type: 'line',
    data: {
      labels: construction.chart?.labels || [],
      datasets: [{
        label: 'Construction achievement',
        data: (construction.chart?.achievement || []).map(bounded),
        borderColor: colors.teal,
        backgroundColor: 'rgba(36, 83, 75, 0.16)',
        fill: true,
        tension: 0.38,
        pointRadius: 4,
        pointHoverRadius: 7,
        pointBackgroundColor: colors.cream,
        pointBorderColor: colors.teal,
        borderWidth: 3,
      }],
    },
    options: trendOptions(colors, 'Achievement'),
  });

  renderHeatmap('constructionHeatmap', data.construction_heatmap || [], 'construction');
  renderIndicators('constructionIndicators', (data.individual || []).filter((item) => item.habit_direction !== 'destruction'));
}

function renderDestruction(data) {
  const destruction = data.destruction || {};
  const visual = data.destruction_visual || {};
  setText('destruction-average', `${bounded(destruction.average_achievement).toFixed(1).replace(/\.0$/, '')}%`);
  setText('destruction-total', destruction.total ?? 0);
  setText('destruction-improving', visual.improving ?? 0);
  setText('destruction-attention', visual.attention ?? 0);

  const usage = visual.usage_chart || { labels: [], actual: [], achievement: [] };
  const colors = chartColors();
  makeChart('destructionUsageChart', {
    type: 'line',
    data: {
      labels: usage.labels,
      datasets: [{
        label: 'Actual usage',
        data: usage.actual,
        borderColor: colors.cream,
        backgroundColor: 'rgba(243, 235, 221, 0.08)',
        fill: true,
        tension: 0.38,
        pointRadius: 4,
        pointBackgroundColor: '#082522',
        pointBorderColor: colors.cream,
        borderWidth: 3,
      }],
    },
    options: trendOptions(colors, 'Actual usage', false),
  });

  makeChart('destructionChart', {
    type: 'bar',
    data: {
      labels: usage.labels,
      datasets: [{
        label: 'Reduction achievement',
        data: (usage.achievement || []).map(bounded),
        backgroundColor: (usage.achievement || []).map((value) => bounded(value) >= 100
          ? 'rgba(36, 83, 75, 0.92)'
          : 'rgba(255, 111, 31, 0.82)'),
        borderRadius: 6,
        maxBarThickness: 38,
      }],
    },
    options: trendOptions(colors, 'Reduction achievement'),
  });

  renderReferences((data.individual || []).filter((item) => item.habit_direction === 'destruction'));
  renderHeatmap('destructionHeatmap', data.destruction_heatmap || [], 'destruction');
}

function renderReferences(habits) {
  const container = document.getElementById('destructionReferences');
  if (!container) return;
  if (!habits.length) {
    container.innerHTML = '<div class="analytics-empty compact">No destruction habits logged.</div>';
    return;
  }
  container.innerHTML = habits.map((habit) => {
    const unit = habit.unit ? ` ${habit.unit}` : '';
    const baseline = formatNumber(habit.baseline);
    const target = formatNumber(habit.target);
    const current = formatNumber(habit.current_actual);
    const achievement = bounded(habit.achievement);
    return `
      <div class="reference-row">
        <div class="reference-heading"><strong>${escapeHtml(habit.name)}</strong><span>${achievement.toFixed(1).replace(/\.0$/, '')}%</span></div>
        <div class="reference-track">
          <span class="reference-baseline" title="Baseline ${baseline}${unit}">Baseline ${baseline}${unit}</span>
          <span class="reference-current ${habit.deteriorating ? 'attention' : ''}" style="width:${achievement}%">Now ${current}${unit}</span>
          <span class="reference-target" title="Target ${target}${unit}">Target ${target}${unit}</span>
        </div>
      </div>`;
  }).join('');
}

function renderHeatmap(id, heatmap, direction) {
  const container = document.getElementById(id);
  if (!container) return;
  container.innerHTML = '';
  const relevant = heatmap.filter((item) => direction ? true : true);
  const end = new Date();
  const days = activePeriod === 'today' ? 1 : activePeriod === 'week' ? 7 : activePeriod === 'month' ? 30 : 84;
  const values = new Map(relevant.map((item) => [item.date, item]));

  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const date = new Date(end);
    date.setDate(end.getDate() - offset);
    const key = date.toISOString().slice(0, 10);
    const entry = values.get(key);
    const level = entry ? Math.min(4, Math.max(1, Math.ceil(entry.achievement / 25))) : 0;
    const cell = document.createElement('span');
    cell.className = `heatmap-cell level-${level}`;
    cell.title = entry
      ? `${formatDate(key)} — ${entry.count} measurement(s), ${entry.achievement.toFixed(1)}% achievement`
      : `${formatDate(key)} — No measurement`;
    cell.setAttribute('aria-label', cell.title);
    container.appendChild(cell);
  }
}

function renderIndicators(id, habits) {
  const container = document.getElementById(id);
  if (!container) return;
  if (!habits.length) {
    container.innerHTML = '<div class="analytics-empty compact">No construction habits logged.</div>';
    return;
  }
  container.innerHTML = habits.map((habit) => {
    const achievement = bounded(habit.achievement);
    return `
      <div class="indicator-row">
        <div class="indicator-heading"><span>${escapeHtml(habit.name)}</span><strong>${achievement.toFixed(1).replace(/\.0$/, '')}%</strong></div>
        <div class="indicator-track"><span style="width:${achievement}%"></span></div>
      </div>`;
  }).join('');
}

function renderIndividualCards(habits) {
  const grid = document.getElementById('individual-habit-grid');
  if (!grid) return;
  if (!habits.length) {
    grid.innerHTML = '<div class="analytics-empty">No habit progress has been logged yet.</div>';
    return;
  }
  grid.innerHTML = '';

  habits.forEach((habit) => {
    const card = document.createElement('article');
    const destruction = habit.habit_direction === 'destruction';
    card.className = `individual-habit-card ${destruction ? 'destruction-card' : 'construction-card'}`;
    const achievement = bounded(habit.achievement);
    const unit = habit.unit ? ` ${habit.unit}` : '';
    const history = Array.isArray(habit.history) ? habit.history : [];
    card.innerHTML = `
      <div class="individual-habit-header">
        <div><span class="habit-type-badge">${destruction ? 'Destruction' : 'Construction'} habit</span><h3>${escapeHtml(habit.name)}</h3></div>
        <span class="status-pill ${habit.improving ? 'positive' : habit.deteriorating ? 'attention' : ''}">${habit.improving ? 'Improving' : habit.deteriorating ? 'Needs attention' : 'Stable'}</span>
      </div>
      <dl class="habit-measurements">
        <div><dt>Current</dt><dd>${formatNumber(habit.current_actual)}${unit}</dd></div>
        ${destruction ? `<div><dt>Baseline</dt><dd>${formatNumber(habit.baseline)}${unit}</dd></div>` : ''}
        <div><dt>Target</dt><dd>${formatNumber(habit.target)}${unit}</dd></div>
        <div><dt>Consistency</dt><dd>${habit.consistency ?? 0} measured days</dd></div>
      </dl>
      <div class="individual-visual-grid">
        <div class="gauge-wrap"><canvas id="gauge-${habit.id}"></canvas><div class="gauge-center"><strong>${achievement.toFixed(1).replace(/\.0$/, '')}%</strong><span>Achievement</span></div></div>
        <div class="individual-trend-wrap"><canvas id="trend-${habit.id}"></canvas></div>
      </div>
      ${renderMiniHeatmap(habit)}
    `;
    grid.appendChild(card);
    renderIndividualGauge(habit.id, achievement);
    renderIndividualTrend(habit, history);
  });
}

function renderIndividualGauge(id, achievement) {
  const canvasId = `gauge-${id}`;
  const colors = chartColors();
  makeChart(canvasId, {
    type: 'doughnut',
    data: {
      labels: ['Achievement', 'Remaining'],
      datasets: [{
        data: [achievement, 100 - achievement],
        backgroundColor: [achievement >= 100 ? colors.teal : colors.orange, '#17433d'],
        borderWidth: 0,
        circumference: 180,
        rotation: 270,
      }],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: '78%',
      plugins: { legend: { display: false }, tooltip: tooltipOptions() },
    },
  });
}

function renderIndividualTrend(habit, history) {
  const canvasId = `trend-${habit.id}`;
  const colors = chartColors();
  if (!history.length) {
    const canvas = document.getElementById(canvasId);
    if (canvas) {
      const ctx = canvas.getContext('2d');
      ctx.font = '600 13px Inter';
      ctx.fillStyle = colors.text;
      ctx.textAlign = 'center';
      ctx.fillText('No progress history yet', canvas.width / 2, canvas.height / 2);
    }
    return;
  }
  const destruction = habit.habit_direction === 'destruction';
  const labels = history.map((entry) => formatDate(entry.date));
  makeChart(canvasId, {
    type: history.length <= 7 ? 'bar' : 'line',
    data: {
      labels,
      datasets: [{
        label: destruction ? 'Actual usage' : 'Actual value',
        data: history.map((entry) => entry.actual_value),
        borderColor: destruction ? colors.cream : colors.teal,
        backgroundColor: destruction ? 'rgba(243, 235, 221, 0.16)' : 'rgba(36, 83, 75, 0.55)',
        borderWidth: 2,
        tension: 0.35,
        pointRadius: 4,
        borderRadius: 5,
      }],
    },
    options: trendOptions(colors, destruction ? 'Actual usage' : 'Actual value', destruction),
  });
}

function renderMiniHeatmap(habit) {
  const dates = (habit.history || []).map((entry) => entry.date);
  const count = new Set(dates).size;
  const squares = Array.from({ length: 14 }, (_, index) => {
    const date = new Date();
    date.setDate(date.getDate() - (13 - index));
    const key = date.toISOString().slice(0, 10);
    const level = dates.includes(key) ? 3 : 0;
    return `<span class="mini-heat level-${level}" title="${formatDate(key)}${level ? ' — measured' : ' — no measurement'}"></span>`;
  }).join('');
  return `<div class="mini-consistency"><span>Recent activity · ${count} measured day(s) in selected history</span><div class="mini-heat-row">${squares}</div></div>`;
}

function horizontalBarOptions(colors) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: 'y',
    plugins: { legend: { display: false }, tooltip: tooltipOptions() },
    scales: {
      x: { min: 0, max: 100, ticks: { color: colors.text, callback: (value) => `${value}%` }, grid: { color: colors.grid } },
      y: { ticks: { color: colors.text }, grid: { display: false } },
    },
  };
}

function trendOptions(colors, axisLabel, positiveDownward = true) {
  return {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: 'index', intersect: false },
    plugins: { legend: { labels: { color: colors.text, usePointStyle: true } }, tooltip: tooltipOptions() },
    scales: {
      x: { ticks: { color: colors.text, maxRotation: 45, minRotation: 0 }, grid: { color: colors.grid } },
      y: {
        beginAtZero: true,
        ticks: { color: colors.text, callback: axisLabel.includes('achievement') ? (value) => `${value}%` : undefined },
        grid: { color: colors.grid },
        title: { display: true, text: axisLabel, color: colors.text },
        ...(axisLabel.includes('achievement') ? { min: 0, max: 100 } : {}),
      },
    },
  };
}

function tooltipOptions() {
  return {
    backgroundColor: '#082522',
    titleColor: '#f3ebdd',
    bodyColor: '#a8b9ad',
    borderColor: '#28504a',
    borderWidth: 1,
    padding: 12,
    cornerRadius: 7,
    displayColors: true,
  };
}

function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value;
}

function formatNumber(value) {
  const number = Number(value);
  return Number.isFinite(number) ? String(Number(number.toFixed(4))) : 'Not set';
}

function formatDate(value) {
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

function escapeHtml(value) {
  const element = document.createElement('span');
  element.textContent = value == null ? '' : String(value);
  return element.innerHTML;
}
