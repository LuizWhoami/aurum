export function initForms() {
    // Evita duplo clique em formulários financeiros
    document.querySelectorAll("form").forEach((form) => {
        form.addEventListener("submit", () => {
            const submitButtons = form.querySelectorAll('button[type="submit"]');
            submitButtons.forEach((btn) => {
                btn.disabled = true;
                btn.dataset.originalText = btn.textContent;
                btn.textContent = "Processando...";
            });
        });
    });

    // Formatação monetária auxiliar em campos com atributo data-money-input
    document.querySelectorAll("[data-money-input]").forEach((input) => {
        input.addEventListener("blur", () => {
            const digits = input.value.replace(/[^\d,-]/g, "").replace(",", ".");
            const parsed = Number(digits);
            if (!Number.isNaN(parsed) && input.value.trim() !== "") {
                input.value = parsed.toLocaleString("pt-BR", {
                    minimumFractionDigits: 2,
                    maximumFractionDigits: 2,
                });
            }
        });
    });
}
