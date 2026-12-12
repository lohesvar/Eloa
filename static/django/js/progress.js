function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return "";
}

const dialog = document.getElementById("progress-dialog");
const form = document.getElementById("progress-form");
const taskInput = document.getElementById("progress-task-id");
const dateInput = document.getElementById("progress-date");
const actualInput = document.getElementById("progress-actual");
const unitOutput = document.getElementById("progress-unit");
const targetOutput = document.getElementById("progress-target");
const notesInput = document.getElementById("progress-notes");
const statusOutput = document.getElementById("progress-status");
const completeInput = document.getElementById("mark-task-complete");

function closeDialog() {
  dialog.hidden = true;
  statusOutput.textContent = "";
}

async function openProgress(taskRow) {
  const taskId = taskRow.dataset.taskId;
  taskInput.value = taskId;
  actualInput.value = "";
  notesInput.value = "";
  completeInput.checked = taskRow.querySelector(".measurable-task-checkbox").checked;
  statusOutput.textContent = "Not logged";

  const goalSummary = taskRow.querySelector(".goal-summary");
  const summaryText = goalSummary ? goalSummary.textContent.replace("Daily target:", "").trim() : "";
  const summaryParts = summaryText.split(" ");
  targetOutput.textContent = summaryText;
  unitOutput.textContent = summaryParts.slice(-1)[0] || "";

  await loadDateProgress(taskId, dateInput.value);
  dialog.hidden = false;
  actualInput.focus();
}

async function loadDateProgress(taskId, logDate) {
  if (!taskId || !logDate) return;
  try {
    const response = await fetch(
      `/django/tasks/${taskId}/progress/history/?log_date=${encodeURIComponent(logDate)}`,
      { headers: { "Accept": "application/json" } }
    );
    const data = await response.json();
    if (data.progress) {
      actualInput.value = data.progress.actual_value;
      notesInput.value = data.progress.notes || "";
      unitOutput.textContent = data.progress.unit_snapshot;
      targetOutput.textContent =
        `${data.progress.target_value_snapshot} ${data.progress.unit_snapshot}`;
      statusOutput.textContent =
        `${data.progress.completion_percentage}% achieved`;
    } else {
      statusOutput.textContent = "Not logged";
    }
  } catch (error) {
    statusOutput.textContent = "Unable to load progress.";
  }
}

document.querySelectorAll(".measurable-task-checkbox").forEach((checkbox) => {
  checkbox.addEventListener("change", (event) => {
    const taskRow = checkbox.closest(".task-row");
    checkbox.checked = false;
    openProgress(taskRow);
  });
});

document.querySelectorAll("[data-open-progress]").forEach((button) => {
  button.addEventListener("click", () => {
    openProgress(button.closest(".task-row"));
  });
});

document.querySelectorAll("[data-close-progress]").forEach((button) => {
  button.addEventListener("click", closeDialog);
});

dateInput.addEventListener("change", () => {
  if (taskInput.value) {
    loadDateProgress(taskInput.value, dateInput.value);
  }
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const taskId = taskInput.value;
  const payload = {
    log_date: dateInput.value,
    actual_value: actualInput.value,
    notes: notesInput.value,
    mark_task_complete: completeInput.checked,
  };

  try {
    const response = await fetch(`/django/tasks/${taskId}/progress/`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCookie("csrftoken"),
        "Accept": "application/json",
      },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      statusOutput.textContent =
        data.error || data.errors?.actual_value?.[0]?.message || "Unable to save.";
      return;
    }
    statusOutput.textContent =
      `${data.progress.completion_percentage}% achieved`;
  } catch (error) {
    statusOutput.textContent = "Unable to save progress.";
  }
});

document.querySelectorAll(".regular-task-checkbox").forEach((checkbox) => {
  checkbox.addEventListener("change", async () => {
    const taskRow = checkbox.closest(".task-row");
    const taskId = taskRow.dataset.taskId;
    try {
      const response = await fetch(`/django/tasks/${taskId}/toggle/`, {
        method: "POST",
        headers: {
          "X-CSRFToken": getCookie("csrftoken"),
          "Accept": "application/json",
        },
      });
      if (!response.ok) checkbox.checked = !checkbox.checked;
    } catch (error) {
      checkbox.checked = !checkbox.checked;
    }
  });
});
