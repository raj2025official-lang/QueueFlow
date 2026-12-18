const message = document.getElementById("message");
const csrfToken = document.querySelector(
    'meta[name="csrf-token"]'
).content;

let currentPage = 1;
const recordsPerPage = 10;
let allTokens = [];

// Update dashboard
async function updateDashboard() {
    const response = await fetch("/status");
    const data = await response.json();

    document.getElementById("current-token").textContent = data.serving;
    document.getElementById("waiting-count").textContent = data.waiting;
    document.getElementById("wait-time").textContent = data.wait_time + " min";
}

// Handle POST requests
async function sendRequest(url) {
    try {
        const response = await fetch(url, {
            method: "POST",
            headers: {
                "X-CSRF-Token": csrfToken
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.message || "Request failed");
        }

        message.style.color = "#059669";

        await refreshAll();
        return data;

    } catch (error) {
        message.textContent = error.message;
        message.style.color = "#dc2626";
        return null;
    }
}

// Generate token
document.getElementById("generate-token").onclick = async function () {
    this.disabled = true;

    try {
        const data = await sendRequest("/generate");

        if (data) {
            message.textContent = "Your token is: " + data.token;
        }
    } finally {
        this.disabled = false;
    }
};

// Call next
document.getElementById("next-token").onclick = async function () {
    const data = await sendRequest("/next");

    if (data) {
        message.textContent = data.token
            ? "Now serving: " + data.token
            : data.message;
    }
};

// Complete service
document.getElementById("complete-token").onclick = async function () {
    const data = await sendRequest("/complete");

    if (data) {
        message.textContent = data.message;
    }
};

// Statistics
async function loadStatistics() {
    const response = await fetch("/statistics");
    const data = await response.json();

    if (!response.ok) return;

    document.getElementById("total-tokens").textContent = data.total;
    document.getElementById("completed-tokens").textContent = data.completed;
    document.getElementById("completion-rate").textContent = data.rate + "%";
}

// Load history
async function loadHistory() {
    const response = await fetch("/history");

    if (!response.ok) return;

    allTokens = await response.json();
    displayHistory();
}

// Display current page
function displayHistory() {
    const tbody = document.getElementById("history-body");
    tbody.replaceChildren();

    const totalPages = Math.max(
        1, Math.ceil(allTokens.length / recordsPerPage)
    );

    currentPage = Math.min(currentPage, totalPages);

    const start = (currentPage - 1) * recordsPerPage;
    const end = start + recordsPerPage;

    const pageTokens = allTokens.slice(start, end);

    pageTokens.forEach(token => {
        const row = tbody.insertRow();

        row.insertCell().textContent = token.token_number;
        row.insertCell().textContent = token.status;
        row.insertCell().textContent = token.created_at;

        const action = row.insertCell();

        if (token.status === "Waiting") {
            const button = document.createElement("button");

            button.textContent = "Cancel";
            button.className = "cancel-btn";
            button.onclick = () => cancelToken(token.id);

            action.appendChild(button);
        } else {
            action.textContent = "--";
        }
    });

    document.getElementById("page-info").textContent =
        "Page " + currentPage + " of " + totalPages;

    document.getElementById("prev-page").disabled =
        currentPage === 1;

    document.getElementById("next-page").disabled =
        currentPage === totalPages;
}

// Previous page
document.getElementById("prev-page").onclick = function () {
    if (currentPage > 1) {
        currentPage--;
        displayHistory();
    }
};

// Next page
document.getElementById("next-page").onclick = function () {
    const totalPages = Math.ceil(
        allTokens.length / recordsPerPage
    );

    if (currentPage < totalPages) {
        currentPage++;
        displayHistory();
    }
};

// Cancel token
async function cancelToken(id) {
    if (!confirm("Are you sure you want to cancel this token?")) {
        return;
    }

    const data = await sendRequest("/cancel/" + id);

    if (data) {
        message.textContent = data.message;
    }
}

// Refresh everything
async function refreshAll() {
    await Promise.all([
        updateDashboard(),
        loadStatistics(),
        loadHistory()
    ]);
}

refreshAll().catch(console.error);

setInterval(() => {
    refreshAll().catch(console.error);
}, 5000);