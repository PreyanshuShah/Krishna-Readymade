(function () {
  const toggle = document.getElementById("hamburger");
  const menu = document.getElementById("mobileMenu");
  const overlay = document.getElementById("mobileMenuOverlay");
  const closeBtn = document.getElementById("mobileMenuClose");

  if (!toggle || !menu || !overlay) {
    return;
  }

  let isOpen = false;

  function setMenuOpen(nextOpen) {
    isOpen = Boolean(nextOpen);
    menu.classList.toggle("open", isOpen);
    overlay.classList.toggle("open", isOpen);
    document.body.classList.toggle("mobile-menu-open", isOpen);
    toggle.setAttribute("aria-expanded", String(isOpen));
    menu.setAttribute("aria-hidden", String(!isOpen));

    if (isOpen && closeBtn) {
      closeBtn.focus();
    } else if (!isOpen) {
      toggle.focus();
    }
  }

  toggle.addEventListener("click", () => {
    setMenuOpen(!isOpen);
  });

  if (closeBtn) {
    closeBtn.addEventListener("click", () => setMenuOpen(false));
  }

  overlay.addEventListener("click", () => setMenuOpen(false));

  menu.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => setMenuOpen(false));
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && isOpen) {
      setMenuOpen(false);
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 1024 && isOpen) {
      setMenuOpen(false);
    }
  });
}());
