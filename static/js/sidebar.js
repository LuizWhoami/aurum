export function initSidebar() {
    const sidebar = document.getElementById("aurum-sidebar");
    const backdrop = document.getElementById("aurum-sidebar-backdrop");
    const toggleBtn = document.getElementById("aurum-mobile-toggle");

    if (!sidebar || !toggleBtn) return;

    const closeSidebar = () => {
        sidebar.classList.remove("is-open");
        if (backdrop) backdrop.classList.remove("is-open");
    };

    toggleBtn.addEventListener("click", () => {
        sidebar.classList.toggle("is-open");
        if (backdrop) backdrop.classList.toggle("is-open");
    });

    if (backdrop) {
        backdrop.addEventListener("click", closeSidebar);
    }

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeSidebar();
    });
}
