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
    root.removeAttribute("data-sidebar-open");
    if (sidebar) sidebar.classList.remove("is-open");
    if (backdrop) backdrop.classList.remove("is-open");
  };

  if (mobileBtn) {
    mobileBtn.addEventListener("click", () => {
      const opening = !sidebar?.classList.contains("is-open");
      if (opening) {
        root.setAttribute("data-sidebar-open", "true");
        sidebar?.classList.add("is-open");
        backdrop?.classList.add("is-open");
      } else {
        closeDrawer();
      }
    });
  }

  if (backdrop) backdrop.addEventListener("click", closeDrawer);

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
    if (e.altKey && e.key.toLowerCase() === "h") {
      e.preventDefault();
      togglePrivacy();
    }
  });

  const togglePrivacy = () => {
    const next = root.getAttribute("data-privacy") !== "true";
    root.setAttribute("data-privacy", String(next));
    localStorage.setItem("aurum_privacy", String(next));
  };
  if (privacyBtn) privacyBtn.addEventListener("click", togglePrivacy);

  if (tooltip) {
    document.querySelectorAll("[data-tip]").forEach((el) => {
      el.addEventListener("mouseenter", () => {
        tooltip.innerHTML = el.getAttribute("data-tip");
        tooltip.style.opacity = "1";
      });
      el.addEventListener("mousemove", (e) => {
        const x = Math.min(window.innerWidth - 240, Math.max(12, e.clientX + 12));
        const y = Math.min(window.innerHeight - 90, Math.max(12, e.clientY - 42));
        tooltip.style.left = x + "px";
        tooltip.style.top = y + "px";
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
