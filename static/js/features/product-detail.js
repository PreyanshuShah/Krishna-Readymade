(function () {
  const CART_API_BASE = "/api/cart/";
  const page = document.querySelector("[data-product-detail-page]");
  if (!page) {
    return;
  }

  const productId = Number(page.dataset.productId);
  const isAuthenticated = document.body.dataset.authenticated === "true";
  const loginUrl = document.body.dataset.loginUrl || "/login/";
  const sizeContainer = document.getElementById("detailSizeSelector");
  const qtyInput = document.getElementById("detailQtyInput");
  const addBtn = document.getElementById("detailAddBtn");
  const feedback = document.getElementById("detailFeedback");
  const stockNote = document.getElementById("detailStockNote");
  const viewCartLink = document.getElementById("detailViewCart");
  const navCartCount = document.getElementById("navCartCount");

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content) {
      return meta.content;
    }
    const cookie = document.cookie
      .split(";")
      .map((item) => item.trim())
      .find((item) => item.startsWith("csrftoken="));
    return cookie ? decodeURIComponent(cookie.split("=")[1]) : "";
  }

  function showFeedback(message, isError = false) {
    if (!feedback) {
      return;
    }
    feedback.textContent = message;
    feedback.classList.toggle("error", isError);
    feedback.hidden = false;
  }

  function selectedSizeButton() {
    if (!sizeContainer) {
      return null;
    }
    return sizeContainer.querySelector(".detail-size-btn.selected");
  }

  function selectedSize() {
    const active = selectedSizeButton();
    return active ? active.dataset.size : "M";
  }

  function selectedSizeStock() {
    const active = selectedSizeButton();
    if (!active || active.dataset.stock === undefined) {
      return 99;
    }
    return Math.max(0, Number(active.dataset.stock || 0));
  }

  function updateStockNote() {
    const stock = selectedSizeStock();
    const size = selectedSize();
    if (stockNote) {
      if (stock > 0) {
        stockNote.textContent = `${stock} in stock for size ${size}.`;
        stockNote.classList.remove("out");
      } else {
        stockNote.textContent = `Size ${size} is currently out of stock.`;
        stockNote.classList.add("out");
      }
    }
    if (qtyInput) {
      qtyInput.max = String(Math.max(1, Math.min(99, stock || 1)));
    }
    if (addBtn) {
      addBtn.disabled = stock < 1;
    }
  }

  function clampedQty() {
    const maxAllowed = Math.max(1, Math.min(99, selectedSizeStock() || 1));
    const value = Number(qtyInput ? qtyInput.value : 1);
    const clamped = Math.max(1, Math.min(maxAllowed, Number.isFinite(value) ? Math.floor(value) : 1));
    if (qtyInput) {
      qtyInput.value = clamped;
    }
    return clamped;
  }

  async function refreshCartCount() {
    if (!isAuthenticated || !navCartCount) {
      return;
    }
    try {
      const response = await fetch(CART_API_BASE, { headers: { "Accept": "application/json" } });
      if (!response.ok) {
        return;
      }
      const data = await response.json();
      const count = Array.isArray(data.items)
        ? data.items.reduce((sum, item) => sum + Number(item.qty || 0), 0)
        : 0;
      navCartCount.textContent = count;
    } catch (_error) {
      // Non-critical UI refresh.
    }
  }

  if (sizeContainer) {
    sizeContainer.addEventListener("click", (event) => {
      const button = event.target.closest(".detail-size-btn");
      if (!button) {
        return;
      }
      sizeContainer.querySelectorAll(".detail-size-btn").forEach((item) => {
        const isSelected = item === button;
        item.classList.toggle("selected", isSelected);
        item.setAttribute("aria-pressed", String(isSelected));
      });
      updateStockNote();
      clampedQty();
    });
  }

  page.addEventListener("click", (event) => {
    const stepButton = event.target.closest("[data-detail-qty-step]");
    if (!stepButton || !qtyInput) {
      return;
    }
    const maxAllowed = Math.max(1, Math.min(99, selectedSizeStock() || 1));
    const next = Math.max(1, Math.min(maxAllowed, clampedQty() + Number(stepButton.dataset.detailQtyStep)));
    qtyInput.value = next;
  });

  if (qtyInput) {
    qtyInput.addEventListener("change", clampedQty);
  }

  if (addBtn) {
    addBtn.addEventListener("click", async () => {
      if (!isAuthenticated) {
        const next = `${window.location.pathname}${window.location.search}`;
        window.location.href = `${loginUrl}?next=${encodeURIComponent(next)}`;
        return;
      }

      const size = selectedSize();
      const quantity = clampedQty();
      addBtn.disabled = true;
      const originalText = addBtn.textContent;
      addBtn.textContent = "ADDING...";

      try {
        const response = await fetch(CART_API_BASE, {
          method: "POST",
          headers: {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken()
          },
          body: JSON.stringify({ product_id: productId, size, quantity })
        });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
          const message = data.error || (data.errors ? Object.values(data.errors)[0] : "Could not add to cart.");
          showFeedback(String(message), true);
          return;
        }
        const count = Array.isArray(data.items)
          ? data.items.reduce((sum, item) => sum + Number(item.qty || 0), 0)
          : 0;
        if (navCartCount) {
          navCartCount.textContent = count;
        }
        showFeedback(`Added size ${size} (qty ${quantity}) to your cart.`);
        if (viewCartLink) {
          viewCartLink.hidden = false;
        }
      } catch (_error) {
        showFeedback("Network problem. Please check your connection and try again.", true);
      } finally {
        addBtn.disabled = false;
        addBtn.textContent = originalText;
      }
    });
  }

  updateStockNote();
  refreshCartCount();
}());
