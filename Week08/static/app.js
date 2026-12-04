const tabs = document.querySelectorAll(".tab");
const panelSingle = document.getElementById("panel-single");
const panelCsv = document.getElementById("panel-csv");
const modelBadge = document.getElementById("model-badge");

// Single comment elements
const singleForm = document.getElementById("single-form");
const commentInput = document.getElementById("comment-input");
const singleSubmit = document.getElementById("single-submit");
const singleClear = document.getElementById("single-clear");
const singleError = document.getElementById("single-error");
const singleResult = document.getElementById("single-result");
const singleBadge = document.getElementById("single-badge");
const singleConfidence = document.getElementById("single-confidence");
const singleBar = document.getElementById("single-bar");
const singleEcho = document.getElementById("single-echo");

// CSV elements
const csvForm = document.getElementById("csv-form");
const csvDropzone = document.getElementById("csv-dropzone");
const csvFileInput = document.getElementById("csv-file");
const fileLabel = document.getElementById("file-label");
const columnPickerRow = document.getElementById("column-picker-row");
const csvColumnSelect = document.getElementById("csv-column");
const csvRowInfo = document.getElementById("csv-row-info");
const csvSubmit = document.getElementById("csv-submit");
const csvClear = document.getElementById("csv-clear");
const csvError = document.getElementById("csv-error");
const csvResultsSection = document.getElementById("csv-results-section");
const csvTableBody = document.getElementById("csv-table-body");
const downloadCsvBtn = document.getElementById("download-csv-btn");
const filterButtons = document.querySelectorAll(".filter-btn");

let selectedFile = null;
let latestCsvResults = [];
let currentFilter = "ALL";

function showError(el, message) {
  el.textContent = message;
  el.classList.remove("hidden");
}

function hideError(el) {
  el.textContent = "";
  el.classList.add("hidden");
}

// Load active model name
fetch("/api/health")
  .then((res) => res.json())
  .then((data) => {
    if (data.model) {
      const shortName = data.model.split("/").pop();
      modelBadge.textContent = shortName;
      modelBadge.title = `Model: ${data.model}`;
    }
  })
  .catch(() => {});

// Tab switching
tabs.forEach((tab) => {
  tab.addEventListener("click", () => {
    tabs.forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    const mode = tab.dataset.tab;
    panelSingle.classList.toggle("hidden", mode !== "single");
    panelCsv.classList.toggle("hidden", mode !== "csv");
  });
});

// Sample comment chips
document.querySelectorAll(".chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    commentInput.value = chip.dataset.sample || "";
    commentInput.focus();
  });
});

singleClear.addEventListener("click", () => {
  commentInput.value = "";
  singleResult.classList.add("hidden");
  hideError(singleError);
});

singleForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError(singleError);

  const text = commentInput.value.trim();
  if (!text) {
    showError(singleError, "Please enter a comment first.");
    return;
  }

  singleSubmit.disabled = true;
  singleSubmit.textContent = "Classifying...";

  try {
    const res = await fetch("/api/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Classification failed.");
    }

    const isPositive = data.sentiment === "POSITIVE";
    const pct = (data.confidence * 100).toFixed(1);

    singleBadge.textContent = data.sentiment;
    singleBadge.className = `badge ${isPositive ? "positive" : "negative"}`;
    singleConfidence.textContent = `${pct}% confidence`;
    singleBar.className = `progress-bar ${isPositive ? "positive" : "negative"}`;
    singleBar.style.width = `${pct}%`;
    singleEcho.textContent = `"${data.comment}"`;
    singleResult.classList.remove("hidden");
  } catch (err) {
    showError(singleError, err.message);
  } finally {
    singleSubmit.disabled = false;
    singleSubmit.textContent = "Classify Comment";
  }
});

// CSV file handling
async function handleCsvFile(file) {
  hideError(csvError);
  csvResultsSection.classList.add("hidden");
  latestCsvResults = [];

  if (!file) {
    return;
  }

  if (!file.name.toLowerCase().endsWith(".csv")) {
    showError(csvError, "Please choose a valid .csv file.");
    return;
  }

  selectedFile = file;
  fileLabel.textContent = `Selected: ${file.name}`;
  csvSubmit.disabled = true;

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch("/api/csv-columns", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Could not read CSV columns.");
    }

    csvColumnSelect.innerHTML = "";
    data.columns.forEach((col) => {
      const option = document.createElement("option");
      option.value = col;
      option.textContent = col;
      if (col === data.default_column) {
        option.selected = true;
      }
      csvColumnSelect.appendChild(option);
    });

    csvRowInfo.textContent = `${data.row_count} row${data.row_count === 1 ? "" : "s"} detected`;
    columnPickerRow.classList.remove("hidden");
    csvSubmit.disabled = false;
  } catch (err) {
    selectedFile = null;
    columnPickerRow.classList.add("hidden");
    showError(csvError, err.message);
  }
}

csvFileInput.addEventListener("change", () => {
  handleCsvFile(csvFileInput.files[0]);
});

csvDropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  csvDropzone.classList.add("dragover");
});

csvDropzone.addEventListener("dragleave", () => {
  csvDropzone.classList.remove("dragover");
});

csvDropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  csvDropzone.classList.remove("dragover");
  const file = e.dataTransfer.files[0];
  if (file) {
    handleCsvFile(file);
  }
});

csvClear.addEventListener("click", () => {
  selectedFile = null;
  csvFileInput.value = "";
  fileLabel.textContent = "Choose a .csv file or drag & drop it here";
  columnPickerRow.classList.add("hidden");
  csvResultsSection.classList.add("hidden");
  csvSubmit.disabled = true;
  latestCsvResults = [];
  hideError(csvError);
});

function renderCsvTable() {
  csvTableBody.innerHTML = "";
  const filtered =
    currentFilter === "ALL"
      ? latestCsvResults
      : latestCsvResults.filter((item) => item.sentiment === currentFilter);

  if (filtered.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 4;
    td.className = "muted";
    td.textContent = "No matching comments in this filter.";
    tr.appendChild(td);
    csvTableBody.appendChild(tr);
    return;
  }

  filtered.forEach((item) => {
    const tr = document.createElement("tr");

    const tdNum = document.createElement("td");
    tdNum.textContent = String(item.row_number);

    const tdComment = document.createElement("td");
    tdComment.textContent = item.comment;

    const tdSentiment = document.createElement("td");
    const badge = document.createElement("span");
    const isPositive = item.sentiment === "POSITIVE";
    badge.className = `badge ${isPositive ? "positive" : "negative"}`;
    badge.textContent = item.sentiment;
    tdSentiment.appendChild(badge);

    const tdConf = document.createElement("td");
    tdConf.textContent = `${(item.confidence * 100).toFixed(1)}%`;

    tr.append(tdNum, tdComment, tdSentiment, tdConf);
    csvTableBody.appendChild(tr);
  });
}

filterButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    filterButtons.forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    currentFilter = btn.dataset.filter;
    renderCsvTable();
  });
});

csvForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  hideError(csvError);

  if (!selectedFile) {
    showError(csvError, "Please select a .csv file first.");
    return;
  }

  csvSubmit.disabled = true;
  csvSubmit.textContent = "Classifying CSV...";

  const formData = new FormData();
  formData.append("file", selectedFile);
  if (csvColumnSelect.value) {
    formData.append("column", csvColumnSelect.value);
  }

  try {
    const res = await fetch("/api/classify-csv", {
      method: "POST",
      body: formData,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "CSV classification failed.");
    }

    document.getElementById("stat-total").textContent = data.summary.total;
    document.getElementById("stat-positive").textContent = data.summary.positive_count;
    document.getElementById("stat-negative").textContent = data.summary.negative_count;
    document.getElementById("stat-rate").textContent = `${data.summary.positive_rate}%`;

    latestCsvResults = data.results;
    currentFilter = "ALL";
    filterButtons.forEach((b) => b.classList.toggle("active", b.dataset.filter === "ALL"));
    renderCsvTable();
    csvResultsSection.classList.remove("hidden");
  } catch (err) {
    showError(csvError, err.message);
  } finally {
    csvSubmit.disabled = false;
    csvSubmit.textContent = "Classify CSV";
  }
});

function escapeCsvCell(value) {
  const str = String(value);
  if (/[",\n\r]/.test(str)) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

downloadCsvBtn.addEventListener("click", () => {
  if (!latestCsvResults.length) {
    return;
  }
  const header = ["row_number", "comment", "sentiment", "confidence"];
  const lines = [
    header.join(","),
    ...latestCsvResults.map((row) =>
      [
        row.row_number,
        escapeCsvCell(row.comment),
        row.sentiment,
        row.confidence,
      ].join(",")
    ),
  ];
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "classified_comments.csv";
  a.click();
  URL.revokeObjectURL(url);
});
