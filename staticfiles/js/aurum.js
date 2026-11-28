document.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const sidebar = document.getElementById("aurum-sidebar");
  const backdrop = document.getElementById("aurum-sidebar-backdrop");
  const collapseBtn = document.getElementById("aurum-sidebar-collapse");
  const mobileBtn = document.getElementById("aurum-mobile-toggle");
  const privacyBtn = document.getElementById("aurum-privacy-toggle");
  const tooltip = document.getElementById("aurum-tooltip");

  if (collapseBtn) {
    collapseBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-sidebar-collapsed") !== "true";
      root.setAttribute("data-sidebar-collapsed", String(next));
      localStorage.setItem("aurum_sidebar_collapsed", String(next));
    });
  }

  const closeDrawer = () => {
    if (sidebar) sidebar.classList.remove("is-open");
    if (backdrop) backdrop.classList.remove("is-open");
  };
  if (mobileBtn) {
    mobileBtn.addEventListener("click", () => {
      sidebar.classList.toggle("is-open");
      backdrop.classList.toggle("is-open");
    });
  }
  if (backdrop) backdrop.addEventListener("click", closeDrawer);

  const togglePrivacy = () => {
    const next = root.getAttribute("data-privacy") !== "true";
    root.setAttribute("data-privacy", String(next));
    localStorage.setItem("aurum_privacy", String(next));
  };
  if (privacyBtn) privacyBtn.addEventListener("click", togglePrivacy);
  document.addEventListener("keydown", (e) => {
    if (e.altKey && e.key.toLowerCase() === "h") {
      e.preventDefault();
      togglePrivacy();
    }
  });

  if (tooltip) {
    document.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mouseenter", () => {
        tooltip.innerHTML = el.getAttribute("data-tip");
        tooltip.style.opacity = "1";
      });
      el.addEventListener("mousemove", (e) => {
        tooltip.style.left = Math.min(window.innerWidth - 220, e.clientX + 12) + "px";
        tooltip.style.top = (e.clientY - 38) + "px";
      });
      el.addEventListener("mouseleave", () => {
        tooltip.style.opacity = "0";
      });
    });
  }

  setTimeout(() => {
    document.querySelectorAll(".aurum-toast-stack .aurum-alert").forEach((el) => el.remove());
  }, 5500);
});
