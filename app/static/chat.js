// Keep a second click from sending the same question while the clinic answers.
const form = document.querySelector('textarea[name="question"]').form;
form.addEventListener("submit", () => {
    const button = form.querySelector("button");
    button.disabled = true;
    button.textContent = "Sending…";
});
