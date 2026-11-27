const expenseForm = document.querySelector("#expense-form");
const importForm = document.querySelector("#import-form");
const formMessage = document.querySelector("#form-message");
const importMessage = document.querySelector("#import-message");
const expensesBody = document.querySelector("#expenses-body");
const refreshButton = document.querySelector("#refresh-button");
const chartCanvas = document.querySelector("#category-chart");
const chartEmpty = document.querySelector("#chart-empty");

let categoryChart = null;

document.querySelector("#expense_date").value =
  new Date().toLocaleDateString("en-CA");

function formatCurrency(value) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2
  }).format(Number(value) || 0);
}

function showMessage(element, message, isError = false) {
  element.textContent = message;
  element.classList.toggle("error", isError);
}

async function loadDashboard() {
  try {
    const [expensesResponse, statsResponse] = await Promise.all([
      fetch("/api/expenses"),
      fetch("/api/statistics")
    ]);

    if (!expensesResponse.ok || !statsResponse.ok) {
      throw new Error("The server could not load dashboard data.");
    }

    const expenses = await expensesResponse.json();
    const stats = await statsResponse.json();

    document.querySelector("#total-spent").textContent = formatCurrency(stats.total_spent);
    document.querySelector("#total-expenses").textContent = stats.total_expenses;
    document.querySelector("#average-expense").textContent = formatCurrency(stats.average_expense);

    renderExpenses(expenses);
    renderCategoryChart(stats.by_category);
  } catch (error) {
    expensesBody.innerHTML = "";
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-state";
    cell.textContent = "Could not load expenses. Check that the Flask server is running.";
    row.appendChild(cell);
    expensesBody.appendChild(row);
  }
}

function renderExpenses(expenses) {
  expensesBody.innerHTML = "";

  if (expenses.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-state";
    cell.textContent = "No expenses yet. Add one using the form above.";
    row.appendChild(cell);
    expensesBody.appendChild(row);
    return;
  }

  expenses.forEach((expense) => {
    const row = document.createElement("tr");
    const values = [
      expense.expense_date,
      expense.title,
      expense.category,
      expense.notes || "—"
    ];

    values.forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.appendChild(cell);
    });

    const amountCell = document.createElement("td");
    amountCell.className = "amount-cell";
    amountCell.textContent = formatCurrency(expense.amount);
    row.appendChild(amountCell);
    expensesBody.appendChild(row);
  });
}

function renderCategoryChart(categories) {
  const hasData = categories.length > 0;
  chartEmpty.hidden = hasData;

  if (categoryChart) {
    categoryChart.destroy();
  }

  categoryChart = new Chart(chartCanvas, {
    type: "doughnut",
    data: {
      labels: categories.map((item) => item.category),
      datasets: [{
        data: categories.map((item) => item.total),
        backgroundColor: [
          "#315efb", "#12b76a", "#f79009", "#7a5af8",
          "#f04438", "#06aed4", "#ee46bc", "#98a2b3"
        ],
        borderWidth: 2,
        borderColor: "#ffffff"
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } }
    }
  });
}

expenseForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  showMessage(formMessage, "Saving…");

  const formData = new FormData(expenseForm);
  const expense = Object.fromEntries(formData.entries());

  try {
    const response = await fetch("/api/expenses", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(expense)
    });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "Could not add expense.");
    }

    expenseForm.reset();
    document.querySelector("#expense_date").value =
      new Date().toLocaleDateString("en-CA");
    showMessage(formMessage, "Expense added successfully.");
    await loadDashboard();
  } catch (error) {
    showMessage(formMessage, error.message, true);
  }
});

importForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const fileInput = document.querySelector("#csv-file");
  if (!fileInput.files.length) {
    showMessage(importMessage, "Choose a CSV file first.", true);
    return;
  }

  const uploadData = new FormData();
  uploadData.append("file", fileInput.files[0]);
  showMessage(importMessage, "Importing…");

  try {
    const response = await fetch("/api/expenses/import", {
      method: "POST",
      body: uploadData
    });
    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "CSV import failed.");
    }

    importForm.reset();
    showMessage(importMessage, result.message);
    await loadDashboard();
  } catch (error) {
    showMessage(importMessage, error.message, true);
  }
});

refreshButton.addEventListener("click", loadDashboard);
loadDashboard();
