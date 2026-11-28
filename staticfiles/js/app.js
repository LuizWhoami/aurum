import { initSidebar } from "./sidebar.js";
import { initModals } from "./modals.js";
import { initForms } from "./forms.js";

document.addEventListener("DOMContentLoaded", () => {
    initSidebar();
    initModals();
    initForms();

    // Auto-dispensa alertas informativos após 6 segundos
    document.querySelectorAll("[data-auto-dismiss]").forEach((alertEl) => {
        setTimeout(() => {
            alertEl.remove();
        }, 6000);
    });
});
