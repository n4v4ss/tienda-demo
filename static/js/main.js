(function () {
  const storeData = window.__STORE_DATA__ || {
    products: [],
    whatsappPhone: "593999999999",
  };

  const state = {
    category: "Todos",
    search: "",
    selections: {}, // { productId: { size: "...", color: "..." } }
    cart: [], // { key, productId, name, price, size, color, qty, maxStock }
  };

  const gridEl = document.getElementById("productsGrid");
  const countEl = document.getElementById("catalogCount");
  const searchInput = document.getElementById("searchInput");
  const cartDrawer = document.getElementById("cartDrawer");
  const cartBackdrop = document.getElementById("cartBackdrop");
  const cartItemsEl = document.getElementById("cartItems");
  const cartTotalEl = document.getElementById("cartTotal");
  const cartCountEl = document.getElementById("cartCount");
  const whatsappBtn = document.getElementById("whatsappCheckoutBtn");
  const toastEl = document.getElementById("toast");

  function showToast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toastEl.classList.remove("show"), 2600);
  }

  function splitCsv(value) {
    return (value || "")
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
  }

  function getStockBadge(stock) {
    if (stock <= 0) {
      return { text: "AGOTADO", cls: "out" };
    }
    if (stock <= 3) {
      return { text: `ÚLTIMAS ${stock} DISPONIBLES`, cls: "low" };
    }
    return { text: `${stock} DISPONIBLES`, cls: "" };
  }

  function getProductUrl(productId) {
    const base = `${window.location.origin}${window.location.pathname}`;
    return `${base}#producto-${productId}`;
  }

  function getFilteredProducts() {
    return storeData.products.filter((p) => {
      const matchesCat =
        state.category === "Todos" ||
        (p.category || "").toLowerCase() === state.category.toLowerCase();
      const query = state.search.trim().toLowerCase();
      const matchesSearch =
        !query ||
        (p.name || "").toLowerCase().includes(query) ||
        (p.description || "").toLowerCase().includes(query) ||
        (p.category || "").toLowerCase().includes(query);
      return matchesCat && matchesSearch;
    });
  }

  function renderProducts() {
    if (!gridEl) return;
    const filtered = getFilteredProducts();
    if (countEl) {
      countEl.textContent = `${filtered.length} ${filtered.length === 1 ? "PRENDA" : "PRENDAS"}`;
    }

    if (filtered.length === 0) {
      gridEl.innerHTML = `
        <div style="grid-column: 1 / -1; border: 1px solid var(--border); padding: 2rem; text-align: center;">
          <p class="font-display" style="margin: 0 0 0.5rem;">SIN RESULTADOS</p>
          <p style="margin: 0; color: var(--muted); font-size: 0.9rem;">
            No se encontraron prendas con ese filtro o búsqueda.
          </p>
        </div>
      `;
      return;
    }

    gridEl.innerHTML = filtered
      .map((p) => {
        const sizes = splitCsv(p.sizes);
        const colors = splitCsv(p.colors);
        const sel = state.selections[p.id] || { size: "", color: "" };
        const badge = getStockBadge(p.stock);
        const isOut = p.stock <= 0;

        return `
          <article class="product-card" id="producto-${p.id}" data-product-id="${p.id}">
            <div class="product-media">
              ${
                p.image_url
                  ? `<img src="${p.image_url}" alt="${p.name}" loading="lazy" />`
                  : `<span class="product-no-photo">FOTOGRAFÍA DE DEMOSTRACIÓN</span>`
              }
              <span class="stock-badge ${badge.cls}">${badge.text}</span>
            </div>

            <div class="product-body">
              <div class="product-meta">
                <span>${p.category}</span>
                <span>REF #${String(p.id).padStart(3, "0")}</span>
              </div>

              <div class="product-header-row">
                <h2 class="product-title font-display">${p.name}</h2>
                <span class="product-price">$${Number(p.price).toFixed(2)}</span>
              </div>

              <p class="product-desc">${p.description || ""}</p>

              <div class="variant-group">
                <span class="variant-label">Talla (obligatoria)</span>
                <div class="variant-options">
                  ${sizes
                    .map(
                      (sz) => `
                    <button
                      type="button"
                      class="variant-chip ${sel.size === sz ? "selected" : ""}"
                      data-select-type="size"
                      data-product-id="${p.id}"
                      data-value="${sz}"
                      ${isOut ? "disabled" : ""}
                    >${sz}</button>
                  `
                    )
                    .join("")}
                </div>
              </div>

              <div class="variant-group">
                <span class="variant-label">Color (obligatorio)</span>
                <div class="variant-options">
                  ${colors
                    .map(
                      (col) => `
                    <button
                      type="button"
                      class="variant-chip ${sel.color === col ? "selected" : ""}"
                      data-select-type="color"
                      data-product-id="${p.id}"
                      data-value="${col}"
                      ${isOut ? "disabled" : ""}
                    >${col}</button>
                  `
                    )
                    .join("")}
                </div>
              </div>

              <div class="variant-error" id="error-${p.id}">
                Selecciona talla y color antes de agregar al carrito.
              </div>

              <div class="product-actions">
                <button
                  type="button"
                  class="btn btn-primary"
                  data-add-to-cart="${p.id}"
                  ${isOut ? "disabled" : ""}
                >
                  ${isOut ? "AGOTADO" : "AGREGAR AL CARRITO"}
                </button>
                <button
                  type="button"
                  class="btn"
                  data-copy-link="${p.id}"
                  title="Copiar enlace de la prenda"
                >
                  ENLACE
                </button>
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    highlightHashProduct();
  }

  function highlightHashProduct() {
    const hash = window.location.hash;
    if (!hash || !hash.startsWith("#producto-")) return;
    const target = document.querySelector(hash);
    if (!target) return;
    target.classList.add("highlighted");
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    setTimeout(() => target.classList.remove("highlighted"), 2600);
  }

  function handleAddToCart(productId) {
    const product = storeData.products.find((item) => item.id === productId);
    if (!product || product.stock <= 0) return;

    const sel = state.selections[productId] || { size: "", color: "" };
    const errorEl = document.getElementById(`error-${productId}`);

    if (!sel.size || !sel.color) {
      if (errorEl) {
        const missing = [];
        if (!sel.size) missing.push("talla");
        if (!sel.color) missing.push("color");
        errorEl.textContent = `Debes seleccionar ${missing.join(" y ")} para agregar.`;
        errorEl.classList.add("visible");
      }
      return;
    }

    if (errorEl) {
      errorEl.classList.remove("visible");
    }

    const key = `${product.id}__${sel.size}__${sel.color}`;
    const existing = state.cart.find((item) => item.key === key);
    const currentQty = existing ? existing.qty : 0;

    if (currentQty + 1 > product.stock) {
      showToast(`Solo hay ${product.stock} unidades disponibles`);
      return;
    }

    if (existing) {
      existing.qty += 1;
    } else {
      state.cart.push({
        key,
        productId: product.id,
        name: product.name,
        price: Number(product.price),
        size: sel.size,
        color: sel.color,
        qty: 1,
        maxStock: Number(product.stock),
      });
    }

    renderCart();
    openCart();
    showToast("Prenda agregada al carrito");
  }

  function changeCartQty(key, delta) {
    const idx = state.cart.findIndex((item) => item.key === key);
    if (idx === -1) return;
    const item = state.cart[idx];
    const nextQty = item.qty + delta;

    if (nextQty <= 0) {
      state.cart.splice(idx, 1);
    } else if (nextQty > item.maxStock) {
      showToast(`Máximo disponible: ${item.maxStock}`);
      return;
    } else {
      item.qty = nextQty;
    }
    renderCart();
  }

  function removeCartItem(key) {
    state.cart = state.cart.filter((item) => item.key !== key);
    renderCart();
  }

  function buildWhatsAppMessage() {
    const lines = [
      "Hola, quiero realizar el siguiente pedido de demostración:",
      "",
    ];

    let total = 0;
    state.cart.forEach((item, index) => {
      const subtotal = item.price * item.qty;
      total += subtotal;
      lines.push(`${index + 1}. *${item.name}*`);
      lines.push(`   Cantidad: ${item.qty}`);
      lines.push(`   Talla: ${item.size} | Color: ${item.color}`);
      lines.push(`   Precio unitario: $${item.price.toFixed(2)} | Subtotal: $${subtotal.toFixed(2)}`);
      lines.push(`   Enlace: ${getProductUrl(item.productId)}`);
      lines.push("");
    });

    lines.push(`*Total del pedido: $${total.toFixed(2)}*`);
    return lines.join("\n");
  }

  function renderCart() {
    const totalUnits = state.cart.reduce((acc, item) => acc + item.qty, 0);
    const totalPrice = state.cart.reduce((acc, item) => acc + item.price * item.qty, 0);

    if (cartCountEl) {
      cartCountEl.textContent = String(totalUnits);
    }
    if (cartTotalEl) {
      cartTotalEl.textContent = `$${totalPrice.toFixed(2)}`;
    }
    if (whatsappBtn) {
      whatsappBtn.disabled = state.cart.length === 0;
    }

    if (!cartItemsEl) return;
    if (state.cart.length === 0) {
      cartItemsEl.innerHTML = `
        <p style="color: var(--muted); font-size: 0.9rem; margin: 1rem 0;">
          Tu carrito está vacío. Selecciona talla y color en cualquier prenda para agregarla.
        </p>
      `;
      return;
    }

    cartItemsEl.innerHTML = state.cart
      .map((item) => {
        const subtotal = item.price * item.qty;
        return `
          <div class="cart-item">
            <div class="cart-item-top">
              <span>${item.name}</span>
              <span>$${subtotal.toFixed(2)}</span>
            </div>
            <div class="cart-item-meta">
              Talla: <strong>${item.size}</strong> · Color: <strong>${item.color}</strong> · Unitario: $${item.price.toFixed(2)}
            </div>
            <div class="cart-item-controls">
              <div class="qty-box">
                <button type="button" data-qty-change="${item.key}" data-delta="-1">−</button>
                <span>${item.qty}</span>
                <button type="button" data-qty-change="${item.key}" data-delta="1">+</button>
              </div>
              <button type="button" class="btn" data-remove-item="${item.key}" style="padding: 0.3rem 0.6rem; font-size: 0.7rem;">
                ELIMINAR
              </button>
            </div>
          </div>
        `;
      })
      .join("");
  }

  function openCart() {
    if (cartDrawer) cartDrawer.classList.add("open");
    if (cartBackdrop) cartBackdrop.classList.add("open");
  }

  function closeCart() {
    if (cartDrawer) cartDrawer.classList.remove("open");
    if (cartBackdrop) cartBackdrop.classList.remove("open");
  }

  // Eventos globales
  document.querySelectorAll(".filter-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.category = btn.dataset.category || "Todos";
      renderProducts();
    });
  });

  if (searchInput) {
    searchInput.addEventListener("input", (e) => {
      state.search = e.target.value || "";
      renderProducts();
    });
  }

  document.addEventListener("click", (e) => {
    const chip = e.target.closest(".variant-chip");
    if (chip) {
      const pid = Number(chip.dataset.productId);
      const type = chip.dataset.selectType;
      const val = chip.dataset.value;
      if (!state.selections[pid]) state.selections[pid] = { size: "", color: "" };
      state.selections[pid][type] = val;
      const errEl = document.getElementById(`error-${pid}`);
      if (errEl) errEl.classList.remove("visible");
      renderProducts();
      return;
    }

    const addBtn = e.target.closest("[data-add-to-cart]");
    if (addBtn) {
      handleAddToCart(Number(addBtn.dataset.addToCart));
      return;
    }

    const copyBtn = e.target.closest("[data-copy-link]");
    if (copyBtn) {
      const pid = Number(copyBtn.dataset.copyLink);
      const url = getProductUrl(pid);
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(() => showToast("Enlace copiado"));
      } else {
        showToast(url);
      }
      return;
    }

    const qtyBtn = e.target.closest("[data-qty-change]");
    if (qtyBtn) {
      changeCartQty(qtyBtn.dataset.qtyChange, Number(qtyBtn.dataset.delta));
      return;
    }

    const removeBtn = e.target.closest("[data-remove-item]");
    if (removeBtn) {
      removeCartItem(removeBtn.dataset.removeItem);
      return;
    }

    if (e.target.closest("#openCartBtn")) {
      openCart();
      return;
    }

    if (e.target.closest("#closeCartBtn") || e.target === cartBackdrop) {
      closeCart();
    }
  });

  if (whatsappBtn) {
    whatsappBtn.addEventListener("click", () => {
      if (state.cart.length === 0) return;
      const cleanPhone = String(storeData.whatsappPhone || "").replace(/\D/g, "");
      const text = encodeURIComponent(buildWhatsAppMessage());
      const url = cleanPhone
        ? `https://wa.me/${cleanPhone}?text=${text}`
        : `https://wa.me/?text=${text}`;
      window.open(url, "_blank", "noopener,noreferrer");
    });
  }

  window.addEventListener("hashchange", highlightHashProduct);

  renderProducts();
  renderCart();
})();