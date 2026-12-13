/* Login and registration form handling */
const form = document.querySelector("form[data-auth]");
const errorBox = document.getElementById("authError");

function showAuthError(message) {
    errorBox.textContent = message;
    errorBox.style.display = "block";
}

form.addEventListener("submit", async (e) => {
    e.preventDefault();
    errorBox.style.display = "none";

    const body = {};
    new FormData(form).forEach((value, key) => (body[key] = value));

    if (!body.email || !body.password || (form.elements.name && !body.name)) {
        return showAuthError("Please fill in all the fields.");
    }
    if (form.elements.confirm && body.password !== body.confirm) {
        return showAuthError("Passwords do not match.");
    }
    delete body.confirm;

    const button = form.querySelector("button[type=submit]");
    button.disabled = true;
    try {
        const res = await fetch(form.dataset.auth, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.error || "Something went wrong. Please try again.");
        window.location.href = data.redirect || "/";
    } catch (err) {
        showAuthError(err instanceof TypeError ? "Cannot reach the server. Make sure the Flask app is running." : err.message);
        button.disabled = false;
    }
});
