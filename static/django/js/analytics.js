let actualChart = null;
let achievementChart = null;
let activeGoalId = null;

const selectors = document.querySelectorAll(".goal-selector");
const periodSelect = document.getElementById("period-select");

async function loadGoalAnalytics() {
  if (!activeGoalId) return;

  const period = periodSelect.value;
  const response = await fetch(
    `/django/analytics/${activeGoalId}/data/?period=${encodeURIComponent(period)}`
  );
  const data = await response.json();
  if (!response.ok) return;

  const analytics = data.analytics;
  const unit = analytics.unit || "";
  document.getElementById("metric-target").textContent =
    analytics.daily_target ? `${analytics.daily_target} ${unit}` : "-";
  document.getElementById("metric-today").textContent =
    analytics.today_actual !== null ? `${analytics.today_actual} ${unit}` : "Not logged";
  document.getElementById("metric-today-percent").textContent =
    analytics.today_percentage !== null ? `${analytics.today_percentage}%` : "-";
  document.getElementById("metric-total").textContent =
    `${analytics.total_actual} ${unit}`;
  document.getElementById("metric-average").textContent =
    `${analytics.average_actual} ${unit}`;
  document.getElementById("metric-achieved").textContent =
    `${analytics.achieved_days}/${analytics.logged_days}`;
  document.getElementById("metric-logged").textContent =
    `${analytics.logged_days}/${analytics.elapsed_days}`;
  document.getElementById("metric-consistency").textContent =
    `${analytics.consistency}%`;
  document.getElementById("metric-best").textContent =
    analytics.best_day
      ? `${analytics.best_day.date} (${analytics.best_day.percentage}%)`
      : "-";

  const labels = analytics.trend.map((day) => day.date);
  const actualValues = analytics.trend.map((day) =>
    day.actual === null ? null : Number(day.actual)
  );
  const targetValues = analytics.trend.map((day) =>
    day.target === null ? null : Number(day.target)
  );
  const percentages = analytics.trend.map((day) =>
    day.percentage === null ? null : Number(day.percentage)
  );

  if (actualChart) actualChart.destroy();
  actualChart = new Chart(
    document.getElementById("actual-target-chart"),
    {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Actual",
            data: actualValues,
            borderColor: "#345B46",
            backgroundColor: "rgba(52,91,70,0.12)",
            spanGaps: false,
          },
          {
            label: "Target",
            data: targetValues,
            borderColor: "#78917B",
            borderDash: [5, 5],
            spanGaps: false,
          },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    }
  );

  if (achievementChart) achievementChart.destroy();
  achievementChart = new Chart(
    document.getElementById("achievement-chart"),
    {
      type: "bar",
      data: {
        labels,
        datasets: [{
          label: "Achievement %",
          data: percentages,
          backgroundColor: "#78917B",
        }],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: true } },
      },
    }
  );

  const historyBody = document.getElementById("history-body");
  historyBody.innerHTML = "";
  [...analytics.trend].reverse().forEach((day) => {
    const row = document.createElement("tr");
    const statusLabel = {
      achieved: "Target achieved",
      partial: "Partially achieved",
      zero: "Zero progress",
      not_logged: "Not logged",
    }[day.status];
    row.innerHTML =
      `<td>${day.date}</td>` +
      `<td>${day.actual === null ? "-" : day.actual}</td>` +
      `<td>${day.target === null ? "-" : day.target}</td>` +
      `<td>${statusLabel}</td>`;
    historyBody.appendChild(row);
  });
}

selectors.forEach((selector) => {
  selector.addEventListener("click", () => {
    selectors.forEach((item) => item.classList.remove("active"));
    selector.classList.add("active");
    activeGoalId = selector.dataset.goalId;
    document.getElementById("analytics-title").textContent =
      selector.dataset.goalTitle;
    loadGoalAnalytics();
  });
});

periodSelect.addEventListener("change", loadGoalAnalytics);

if (selectors.length) {
  activeGoalId = selectors[0].dataset.goalId;
  loadGoalAnalytics();
}
