"use strict";

// Same origin when FastAPI serves the page. From a separate dev server (Live Server,
// Vite, etc.) on one of the usual ports, call the API on port 8000.
const API_BASE = window.TWIGGY_API_BASE ??
  (["localhost", "127.0.0.1"].includes(location.hostname) && ["3000", "5173", "5500", "5501", "8080"].includes(location.port)
    ? `http://${location.hostname}:8000` : "");
const uid = "demo-user";
const $ = (id) => document.getElementById(id);
let trackTimer = null;

async function api(path, { method = "GET", body } = {}) {
  let response;
  try {
    response = await fetch(API_BASE + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the server. Start it, then open http://127.0.0.1:8000");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : `Request failed (${response.status})`);
  }
  return data;
}

// All text goes in through textContent, so menu data is never run as HTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(label, onClick, className) {
  const node = el("button", label, className);
  node.type = "button";
  node.addEventListener("click", async () => {
    node.disabled = true;
    try { await onClick(); } catch (error) { msg(error.message); } finally { node.disabled = false; }
  });
  return node;
}

function msg(text) {
  $("chat").append(el("div", text, "bubble"));
  $("chat").scrollTop = $("chat").scrollHeight;
}

const allergyList = () => $("allergies").value.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean);

function preferences() {
  return {
    user_id: uid,
    budget: $("budget").value === "" ? null : Number($("budget").value),
    dietary: $("dietary").value || null,
    allergies: allergyList(),
  };
}

function dish(item, restaurantLine) {
  const node = el("div", undefined, "dish");
  const details = [restaurantLine, item.is_vegetarian ? "Vegetarian" : "Non-vegetarian",
    item.is_spicy ? "Spicy" : "Mild",
    item.allergens ? `Allergens: ${item.allergens.split(";").join(", ")}` : "No allergens recorded"];
  node.append(el("b", item.name), ` — ₹${item.price}`, el("br"),
    el("span", item.description, "muted"), el("br"),
    el("span", details.filter(Boolean).join(" · "), "muted"), el("br"),
    button("Add to cart", async () => {
      await api("/api/cart", { method: "POST", body: { user_id: uid, item_id: item.id, quantity: 1 } });
      msg(`Added ${item.name} to your cart.`);
      await loadCart();
    }));
  return node;
}

async function ask() {
  const text = $("prompt-input").value.trim();
  if (!text) { msg("Type what you would like to eat first."); return; }
  msg("You: " + text);
  // Allergies already listed stay in force until the user removes them.
  const data = await api("/api/genie/search", { method: "POST", body: { message: text, allergies: allergyList() } });
  const intent = data.intent;
  $("allergies").value = intent.allergies.join(", ");
  if (intent.max_price !== null) $("budget").value = intent.max_price;
  if (intent.diet) $("dietary").value = intent.diet === "vegetarian" ? "vegetarian" : "";
  clearReview();
  $("prompt-input").value = "";
  $("results").replaceChildren(el("h3", "Matching dishes"),
    ...data.items.map((x) => dish(x, `${x.restaurant_name} · ${x.city} · ${x.delivery_minutes} min`)));
  if (!data.items.length) $("results").append(el("p", "No matching items found."));
  msg(`I found ${data.items.length} matching dish(es). Add one, then review before confirming.`);
  data.warnings.forEach(msg);
}

async function browse() {
  const data = await api("/api/restaurants");
  $("results").replaceChildren(el("h3", "Restaurants"));
  for (const r of data.restaurants) {
    const card = el("div", undefined, "dish");
    const menuBox = el("div");
    menuBox.hidden = true;
    const toggle = button("View menu", async () => {
      if (menuBox.hidden && !menuBox.childElementCount) {
        const m = await api(`/api/restaurants/${encodeURIComponent(r.id)}/menu`);
        menuBox.append(...(m.items.length ? m.items.map((x) => dish(x, x.category)) : [el("p", "No menu items.")]));
      }
      menuBox.hidden = !menuBox.hidden;
      toggle.textContent = menuBox.hidden ? "View menu" : "Hide menu";
    });
    card.append(el("b", r.name), el("br"),
      el("span", `${r.city} · ${r.cuisine} · ★ ${r.rating} · ${r.delivery_minutes} min`, "muted"), el("br"),
      toggle, menuBox);
    $("results").append(card);
  }
}

function clearReview() { $("review").replaceChildren(); }

async function loadCart() {
  const data = await api(`/api/cart/${uid}`);
  clearReview();
  if (!data.items.length) { $("cart").textContent = "Empty"; return; }
  const change = (item, quantity) => async () => {
    await api(`/api/cart/${uid}/${encodeURIComponent(item.item_id)}`, { method: "PUT", body: { quantity } });
    await loadCart();
  };
  $("cart").replaceChildren(...data.items.map((x) => {
    const row = el("div", undefined, "dish");
    const minus = button("−", change(x, x.quantity - 1), "small");
    const plus = button("+", change(x, x.quantity + 1), "small");
    const remove = button("Remove", change(x, 0), "small");
    minus.setAttribute("aria-label", `Decrease ${x.name}`);
    plus.setAttribute("aria-label", `Increase ${x.name}`);
    row.append(`${x.name} × ${x.quantity} — ₹${x.price * x.quantity}`, el("br"),
      el("span", x.restaurant_name, "muted"), el("br"), minus, plus, remove);
    return row;
  }), el("b", `Total ₹${data.total}`));
}

async function review() {
  const prefs = preferences();
  const data = await api("/api/checkout/preview", { method: "POST", body: prefs });
  clearReview();
  const box = $("review");
  if (!data.can_place_order) {
    box.append(...data.problems.map((p) => el("div", p, "problem")));
    return;
  }
  box.append(el("h4", "Checkout preview"),
    ...data.cart.items.map((x) => el("div", `${x.name} × ${x.quantity} — ₹${x.price * x.quantity}`)),
    el("b", `Total ₹${data.cart.total}`),
    el("p", "All checks passed. Please confirm to place order."),
    button("Confirm and place order", place));
}

async function place() {
  if (!confirm("Confirm this order?")) return;
  try {
    const data = await api("/api/orders", { method: "POST", body: { ...preferences(), confirmed: true } });
    await loadCart();
    $("review").textContent = "Order placed: " + data.order_id;
    $("order-id").value = data.order_id;
    await track();
  } catch (error) {
    clearReview();
    $("review").append(el("div", error.message, "problem"));
  }
}

async function track() {
  clearTimeout(trackTimer);
  const id = $("order-id").value.trim();
  if (!id) { $("tracking").textContent = "Enter an order ID."; return; }
  try {
    const o = await api(`/api/orders/${encodeURIComponent(id)}`);
    $("tracking").replaceChildren(
      el("b", `Status: ${o.status.replaceAll("_", " ")}`),
      el("div", `Order ${o.id} · ${new Date(o.created_at).toLocaleString()}`, "muted"),
      ...o.items.map((x) => el("div", `${x.name} × ${x.quantity}`)),
      el("div", `Total ₹${o.total}`),
      el("div", "Status is simulated.", "muted"));
    if (o.status !== "delivered") trackTimer = setTimeout(track, 10000);
  } catch (error) {
    $("tracking").textContent = error.message;
  }
}

function bind(id, action) {
  $(id).addEventListener("click", async () => {
    $(id).disabled = true;
    try { await action(); } catch (error) { msg(error.message); } finally { $(id).disabled = false; }
  });
}
bind("find-btn", ask);
bind("browse-btn", browse);
bind("review-btn", review);
bind("track-btn", track);
["budget", "dietary", "allergies"].forEach((id) => $(id).addEventListener("input", clearReview));
loadCart().catch((error) => msg(error.message));
