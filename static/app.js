"use strict";
let csrf = "",
  user = null,
  plays = [],
  current = null,
  seatList = [];
const selected = new Set();
let seatsRequest = 0,
  seatsLoading = false;
const $ = (s) => document.querySelector(s);
const money = (n) =>
  new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency: "RUB",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(n / 100);
const date = (s) =>
  new Date(s).toLocaleString("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  });
function message(text, error = false) {
  $("#message").textContent = text;
  $("#message").className = error ? "error" : "";
}
async function api(path, method = "GET", body) {
  const options = { method, headers: { "X-CSRF-Token": csrf } };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("Сервер вернул непонятный ответ. Повторите запрос.");
  }
  if (!response.ok) {
    if (
      path !== "/api/session" &&
      (data.code === "csrf_expired" ||
        (response.status === 401 && path !== "/api/login"))
    ) {
      await refreshSession();
      $("#orders").replaceChildren();
      $("#stats").replaceChildren();
      show("catalog");
      const expired = new Error(
        "Сессия изменилась. Войдите заново при необходимости и повторите действие.",
      );
      expired.status = response.status;
      throw expired;
    }
    const error = new Error(data.error || "Ошибка запроса");
    error.status = response.status;
    throw error;
  }
  return data;
}
function node(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function button(text, fn, cls = "primary small") {
  const n = node("button", text, cls);
  n.addEventListener("click", () =>
    Promise.resolve()
      .then(fn)
      .catch((e) => message(e.message, true)),
  );
  return n;
}
function show(view) {
  if (view !== "seats") {
    seatsRequest++;
    seatsLoading = false;
  }
  document
    .querySelectorAll("main>section")
    .forEach((n) => (n.hidden = n.id !== view + "-view"));
  document
    .querySelectorAll(".nav")
    .forEach((n) => n.classList.toggle("active", n.dataset.view === view));
}
async function refreshSession() {
  const s = await api("/api/session");
  csrf = s.csrf;
  user = s.user;
  $("#account").textContent = user ? user.full_name + " · Выйти" : "Войти";
  $("#admin-nav").hidden = user?.role !== "admin";
}
function renderPlays() {
  const q = $("#search").value.trim().toLocaleLowerCase("ru");
  const root = $("#plays");
  root.replaceChildren();
  plays
    .filter((p) => p.title.toLocaleLowerCase("ru").includes(q))
    .forEach((p, i) => {
      const card = node("article"),
        poster = node("div", undefined, "poster tone-" + (i % 3));
      poster.append(
        node("b", String(p.id).padStart(2, "0")),
        node("span", p.genre.toUpperCase()),
      );
      const body = node("div", undefined, "card-body");
      body.append(
        node("p", date(p.starts_at) + " · " + p.duration_min + " мин", "meta"),
        node("h2", p.title),
        node("p", p.description, "muted"),
      );
      const bottom = node("div", undefined, "card-bottom");
      bottom.append(
        node("strong", money(p.price_minor)),
        button("Выбрать места ↗", () => openSeats(p)),
      );
      body.append(bottom);
      card.append(poster, body);
      root.append(card);
    });
  if (!root.children.length)
    root.append(
      node("p", "Спектакли не найдены. Измените поисковый запрос.", "muted"),
    );
}
async function openSeats(p) {
  const requestId = ++seatsRequest;
  seatsLoading = true;
  $("#book").disabled = true;
  let seats;
  try {
    seats = await api(`/api/performances/${p.id}/seats`);
  } catch (error) {
    if (requestId !== seatsRequest) return;
    seatsLoading = false;
    throw error;
  }
  if (requestId !== seatsRequest) return;
  current = p;
  selected.clear();
  seatList = seats;
  seatsLoading = false;
  $("#seat-title").textContent = p.title;
  $("#seat-detail").textContent =
    date(p.starts_at) +
    " (МСК) · " +
    p.hall +
    " · " +
    money(p.price_minor) +
    " за место";
  $("#seats").replaceChildren();
  let row = -1;
  seats.forEach((s) => {
    if (row !== s.row_no) {
      row = s.row_no;
      $("#seats").append(node("span", "Ряд " + row, "row-label"));
    }
    const b = button(
      s.occupied ? "×" : s.seat_no,
      () => {
        if (selected.has(s.id)) selected.delete(s.id);
        else if (selected.size < 8) selected.add(s.id);
        else throw new Error("Не более 8 мест в заказе.");
        message("");
        b.classList.toggle("selected", selected.has(s.id));
        b.textContent = selected.has(s.id) ? "✓" : s.seat_no;
        b.setAttribute("aria-pressed", String(selected.has(s.id)));
        updateTotal();
      },
      "seat",
    );
    b.disabled = Boolean(s.occupied);
    b.setAttribute(
      "aria-label",
      `Ряд ${s.row_no}, место ${s.seat_no}${s.occupied ? ", занято" : ""}`,
    );
    b.setAttribute("aria-pressed", "false");
    $("#seats").append(b);
  });
  updateTotal();
  show("seats");
  window.scrollTo(0, 0);
}
function updateTotal() {
  $("#total").textContent = money(selected.size * current.price_minor);
  $("#selection").textContent = selected.size
    ? "Выбрано мест: " +
      selected.size +
      ". " +
      seatList
        .filter((s) => selected.has(s.id))
        .map((s) => `Ряд ${s.row_no}, место ${s.seat_no}`)
        .join("; ")
    : "Выберите места на схеме.";
  $("#book").disabled = selected.size === 0;
}
async function loadOrders() {
  if (!user) {
    $("#login-dialog").showModal();
    return;
  }
  const orders = await api("/api/orders"),
    root = $("#orders");
  root.replaceChildren();
  show("orders");
  if (!orders.length)
    root.append(
      node("p", "Пока нет заказов. Выберите спектакль в афише.", "muted"),
    );
  orders.forEach((o) => {
    const item = node("div", undefined, "order"),
      text = node("div"),
      actions = node("div", undefined, "order-actions");
    const status = {
      pending: "Ожидает учебной оплаты",
      paid: "Учебная оплата выполнена",
      cancelled: "Отменён",
    }[o.status];
    text.append(
      node("h2", o.title + " · Заказ № " + o.id),
      node("p", date(o.starts_at) + " (МСК) · " + o.hall),
      node(
        "p",
        o.seats.map((s) => `Ряд ${s.row_no}, место ${s.seat_no}`).join("; "),
      ),
      node(
        "p",
        `${status} · мест: ${o.quantity} · ${money(o.total_minor)}`,
        "muted",
      ),
    );
    if (o.status === "pending") {
      actions.append(
        button("Оплатить · ДЕМО", async () => {
          await api(`/api/orders/${o.id}/pay`, "POST", {});
          await loadOrders();
          message("Демонстрационная оплата выполнена. Деньги не списывались.");
        }),
        button(
          "Отменить",
          async () => {
            await api(`/api/orders/${o.id}/cancel`, "POST", {});
            await loadOrders();
            message("Бронь отменена. Места снова доступны.");
          },
          "outline",
        ),
      );
    } else if (o.status === "paid") {
      const a = node("a", "Скачать учебный билет", "primary small link");
      a.href = `/api/orders/${o.id}/ticket`;
      a.download = `ticket-${o.id}.txt`;
      actions.append(a);
    }
    item.append(text, actions);
    root.append(item);
  });
}
document.querySelectorAll("[data-view]").forEach((b) =>
  b.addEventListener("click", async (e) => {
    e.preventDefault();
    try {
      message("");
      if (b.dataset.view === "orders") await loadOrders();
      else if (b.dataset.view === "admin") {
        const s = await api("/api/admin/stats");
        $("#stats").replaceChildren();
        for (const [k, v] of [
          ["Заказов", s.orders],
          ["Учебная сумма", money(s.paid_minor)],
          ["Событий", s.events],
        ]) {
          const n = node("div", k, "stat");
          n.append(node("strong", v));
          $("#stats").append(n);
        }
        show("admin");
      } else show(b.dataset.view);
    } catch (e) {
      message(e.message, true);
    }
  }),
);
$("#search").addEventListener("input", renderPlays);
$("#account").addEventListener("click", async () => {
  try {
    if (user) {
      await api("/api/logout", "POST", {});
      await refreshSession();
      show("catalog");
      message("Вы вышли из учебной учётной записи.");
    } else $("#login-dialog").showModal();
  } catch (e) {
    message(e.message, true);
  }
});
$("#close-login").addEventListener("click", () => $("#login-dialog").close());
$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const f = new FormData(e.target);
    const r = await api("/api/login", "POST", Object.fromEntries(f));
    csrf = r.csrf;
    await refreshSession();
    $("#login-dialog").close();
    $("#login-error").textContent = "";
    message("Вы вошли. Теперь можно бронировать места.");
  } catch (err) {
    $("#login-error").textContent = err.message;
  }
});
$("#book").addEventListener("click", async () => {
  if (seatsLoading) return;
  if (!user) {
    $("#login-dialog").showModal();
    return;
  }
  const b = $("#book");
  b.disabled = true;
  try {
    await api("/api/orders", "POST", {
      performance_id: current.id,
      seats: [...selected],
    });
    await loadOrders();
    message("Бронь создана. Можно выполнить демонстрационную оплату.");
  } catch (e) {
    message(e.message, true);
    if (e.status === 409) {
      try {
        await openSeats(current);
      } catch (refreshError) {
        message(refreshError.message, true);
      }
    }
  } finally {
    b.disabled = selected.size === 0;
  }
});
(async () => {
  try {
    await refreshSession();
    plays = await api("/api/performances");
    renderPlays();
  } catch (e) {
    message("Не удалось загрузить данные: " + e.message, true);
  }
})();
