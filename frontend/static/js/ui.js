

(function () {
  const API = {
    lists: "/api/tasks/lists/",
    tasks: "/api/tasks/",
    users: "/api/users/choices/",
  };

  const qs = (s, r = document) => r.querySelector(s);
  const qsa = (s, r = document) => Array.from(r.querySelectorAll(s));
  const el = (tag, cls) => Object.assign(document.createElement(tag), cls || {});

  const csrf = () =>
    document.querySelector('meta[name="csrf-token"]')?.content ||
    (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] ||
    "";

  const headers = () => ({
    "Content-Type": "application/json",
    "X-CSRFToken": csrf(),
  });

async function jget(url) {
  const r = await authFetch(url);
  if (!r.ok) throw new Error("GET " + url + " " + r.status);
  return r.json();
}
async function jpost(url, body) {
  const r = await authFetch(url, { method: "POST", body: JSON.stringify(body) });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
async function jpatch(url, body) {
  const r = await authFetch(url, { method: "PATCH", body: JSON.stringify(body) });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

  // --- Toasts ---
  function toast(msg) {
    const box = qs("#toasts");
    const t = el("div", { className: "toast", innerText: msg });
    box.appendChild(t);
    setTimeout(() => t.remove(), 4000);
  }

  // --- Notifications panel ---
  function pushNotif({ level = "info", title = "", text = "" }) {
    const panel = qs("#notif-panel");
    const n = el("div", { className: "notif " + (level || "") });
    const h = el("div", { innerHTML: `<b>${title}</b>` });
    const p = el("div", { className: "muted", innerText: text });
    n.append(h, p);
    panel.prepend(n);
  }

  // --- Lists / Users choices ---
  async function loadLists() {
    const data = await jget(API.lists);
    const selects = [qs("#filter-list"), qs("#task-list")];
    selects.forEach((s) => {
      s.innerHTML = "";
      const optAny = el("option", { value: "", innerText: s.id === "filter-list" ? "Все списки" : "Выберите список" });
      s.appendChild(optAny);
      data.forEach((l) => {
        const o = el("option", { value: l.id, innerText: l.name });
        s.appendChild(o);
      });
    });
    return data;
  }

  async function loadUsers() {
    const data = await jget(API.users);
    const select = qs("#task-assignee");
    select.innerHTML = "";
    const opt = el("option", { value: "", innerText: "Без исполнителя" });
    select.appendChild(opt);
    data.forEach((u) => {
      const o = el("option", { value: u.id, innerText: u.email || u.username || `user#${u.id}` });
      select.appendChild(o);
    });
    return data;
  }

  // --- Tasks ---
  function counters(tasks) {
    qs("#count-all").innerText = tasks.length;
    qs("#count-done").innerText = tasks.filter((t) => t.is_done).length;
    qs("#count-open").innerText = tasks.filter((t) => !t.is_done).length;
  }

  function taskNode(t) {
    const item = el("div", { className: "item", dataset: { id: t.id } });
    const title = el("div", { className: "title", innerText: t.title });
    if (t.is_done) title.style.textDecoration = "line-through";

    const meta = el("div", { className: "muted" });
    const due = t.due_at ? new Date(t.due_at) : null;
    const now = new Date();
    const overdue = due && !t.is_done && due < now;
    meta.innerHTML =
      `Список: <span class="badget">${t.list_name || t.list}</span> • ` +
      `Исп.: <span class="badget">${t.assignee_name || (t.assignee ? `#${t.assignee}` : '—')}</span> • ` +
      (due
        ? `Дедлайн: <span class="badget due ${overdue ? "overdue" : ""}">${due.toLocaleString()}</span>`
        : `Дедлайн: <span class="badget">—</span>`);

    const acts = el("div", { className: "actions" });

    const btnDone = el("button", { innerText: t.is_done ? "Снять ✓" : "Готово ✓" });
    btnDone.addEventListener("click", async () => {
      const upd = await jpatch(`${API.tasks}${t.id}/`, { is_done: !t.is_done });
      window.UI.upsertTask(upd);
      toast(upd.is_done ? "Задача выполнена" : "Задача снова открыта");
    });

    const selAssignee = el("select");
    selAssignee.appendChild(el("option", { value: "", innerText: "— исполнитель —" }));
    qsa("#task-assignee option").forEach((o) => {
      if (o.value === "") return;
      selAssignee.appendChild(el("option", { value: o.value, innerText: o.innerText }));
    });
    if (t.assignee) selAssignee.value = String(t.assignee);
    selAssignee.addEventListener("change", async (e) => {
      const upd = await jpatch(`${API.tasks}${t.id}/`, { assignee: e.target.value || null });
      window.UI.upsertTask(upd);
      toast("Назначен исполнитель");
    });

    acts.append(btnDone, selAssignee);
    item.append(title, meta, acts);
    return item;
  }

  function renderTasks(list) {
    const box = qs("#tasks");
    box.innerHTML = "";
    list.forEach((t) => box.appendChild(taskNode(t)));
    counters(list);
  }

  async function loadTasks() {
    // Собираем фильтры
    const params = new URLSearchParams();
    const listId = qs("#filter-list").value;
    const status = qs("#filter-status").value;
    const q = qs("#filter-q").value.trim();

    if (listId) params.set("list", listId);
    if (q) params.set("search", q);
    if (status === "done") params.set("is_done", "true");
    if (status === "open") params.set("is_done", "false");
    if (status === "overdue") params.set("overdue", "true");

    const data = await jget(API.tasks + (params.toString() ? `?${params}` : ""));
    renderTasks(data);
    return data;
  }

  // --- Создание ---
  async function createList() {
    const name = qs("#new-list-name").value.trim();
    if (!name) return toast("Введите название списка");
    await jpost(API.lists, { name });
    qs("#new-list-name").value = "";
    await loadLists();
    toast("Список создан");
  }

  async function createTask() {
    const title = qs("#task-title").value.trim();
    if (!title) return toast("Введите заголовок задачи");
    const body = {
      title,
      description: qs("#task-desc").value.trim() || "",
      list: qs("#task-list").value || null,
      due_at: qs("#task-due").value ? new Date(qs("#task-due").value).toISOString() : null,
      assignee: qs("#task-assignee").value || null,
    };
    const t = await jpost(API.tasks, body);
    ["#task-title", "#task-desc", "#task-due"].forEach((s) => (qs(s).value = ""));
    toast("Задача добавлена");
    // UI обновится также через WebSocket, но на случай задержки:
    window.UI.upsertTask(t);
  }

  // --- Публичный API для ws.js ---
  window.UI = {
    init: async () => {
      await Promise.all([loadLists(), loadUsers()]);
      await loadTasks();
      // события
      qs("#btn-apply").addEventListener("click", loadTasks);
      qs("#btn-clear").addEventListener("click", async () => {
        qs("#filter-list").value = "";
        qs("#filter-status").value = "";
        qs("#filter-q").value = "";
        await loadTasks();
      });
      qs("#btn-create-list").addEventListener("click", createList);
      qs("#btn-create-task").addEventListener("click", createTask);
      // автоперезагрузка по изменению фильтров
      ["#filter-list", "#filter-status"].forEach((s) =>
        qs(s).addEventListener("change", loadTasks)
      );
      document.addEventListener("visibilitychange", () => {
        // можно отправлять в WS статус активности вкладки
        if (window.WS && WS.sendSafe) WS.sendSafe({ type: "visibility", active: !document.hidden });
      });
    },
    upsertTask: (task) => {
      const box = qs("#tasks");
      const old = box.querySelector(`.item[data-id="${task.id}"]`);
      const node = taskNode(task);
      if (old) old.replaceWith(node);
      else box.prepend(node);
      // обновим счётчики — простая стратегия: перечитать всё не будем, корректируем по месту нельзя без контекста — перерисуем:
      // (на реальном проекте лучше через локальный store)
      // здесь просто запросим актуальный список по текущим фильтрам:
      loadTasks().catch(() => {});
    },
    removeTask: (task_id) => {
      const old = qs(`#tasks .item[data-id="${task_id}"]`);
      if (old) old.remove();
      loadTasks().catch(() => {});
    },
    notify: pushNotif,
    toast,
    reload: loadTasks,
  };

  // bootstrap
  window.addEventListener("DOMContentLoaded", () => window.UI.init());
})();
