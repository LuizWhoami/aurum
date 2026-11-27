export function initModals() {
    document.querySelectorAll("[data-modal-open]").forEach((trigger) => {
        trigger.addEventListener("click", () => {
            const targetId = trigger.getAttribute("data-modal-open");
            const dialog = document.getElementById(targetId);
            if (dialog && typeof dialog.showModal === "function") {
                dialog.showModal();
            }
        });
    });

    document.querySelectorAll("[data-modal-close]").forEach((closer) => {
        closer.addEventListener("click", () => {
            const dialog = closer.closest("dialog");
            if (dialog) dialog.close();
        });
    });
}
