const message = document.getElementById("message");

async function updateDashboard() {
    const response = await fetch("/status");
    const data = await response.json();

    document.getElementById("current-token").textContent =
        data.serving;

    document.getElementById("waiting-count").textContent =
        data.waiting;

    document.getElementById("wait-time").textContent =
        data.wait_time + " min";
}

const button = document.getElementById("generate-token");

button.addEventListener("click", async function () {
    button.disabled = true;

    try {
        const response = await fetch("/generate", {
            method: "POST"
        });

        if (!response.ok) throw new Error("Request failed");

        const data = await response.json();

        message.textContent = "Your token is: " + data.token;
        message.style.color = "#059669";

        await updateDashboard();

    } catch (error) {
        message.textContent = "Unable to generate token.";
    } finally {
        button.disabled = false;
    }
});

updateDashboard().catch(console.error);

setInterval(() => {
    updateDashboard().catch(console.error);
}, 5000);