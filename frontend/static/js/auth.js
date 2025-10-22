// Простая авторизация на JWT (SimpleJWT).
// Эндпоинты — поправь под свои, если отличаются.
const AUTH = {
  register: "/api/users/register/",
  login: "/api/users/login/",
  refresh: "/api/users/refresh/",
  me: "/api/users/me/",
};

const Token = {
  set({ access, refresh }) {
    localStorage.setItem("access", access);
    localStorage.setItem("refresh", refresh);
  },
  get() { return { access: localStorage.getItem("access"), refresh: localStorage.getItem("refresh") }; },
  clear() { localStorage.removeItem("access"); localStorage.removeItem("refresh"); },
  isAuthed() { return !!localStorage.getItem("access"); }
};

async function authFetch(url, opts = {}, retry = true) {
  const { access } = Token.get();
  const headers = new Headers(opts.headers || {});
  if (access) headers.set("Authorization", "Bearer " + access);
  headers.set("Content-Type", "application/json");
  const resp = await fetch(url, { ...opts, headers });

  if (resp.status !== 401) return resp;

  // 401 → пробуем refresh
  if (!retry) return resp;
  const r = await fetch(AUTH.refresh, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh: Token.get().refresh }),
  });
  if (!r.ok) { Token.clear(); renderAuthGate(true); throw new Error("Unauthorized"); }
  const data = await r.json();
  Token.set({ access: data.access, refresh: Token.get().refresh });
  // повторяем запрос
  const headers2 = new Headers(opts.headers || {});
  headers2.set("Authorization", "Bearer " + data.access);
  headers2.set("Content-Type", "application/json");
  return fetch(url, { ...opts, headers: headers2 });
}

async function doRegister(e) {
  e?.preventDefault();
  const email = document.getElementById("reg-email").value.trim();
  const password = document.getElementById("reg-pass").value;
  const password2 = document.getElementById("reg-pass2").value;
  const body = { email, password, password2 }; // если у тебя username — добавь сюда
  const r = await fetch(AUTH.register, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!r.ok) { showAuthError(await r.text()); return; }
  // после регистрации сразу логинимся
  document.getElementById("login-email").value = email;
  document.getElementById("login-pass").value = password;
  return doLogin();
}

async function doLogin(e) {
  e?.preventDefault();
  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-pass").value;
  const r = await fetch(AUTH.login, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email, password }),
  });
  if (!r.ok) { showAuthError(await r.text()); return; }
  const data = await r.json(); // {access, refresh}
  Token.set(data);
  await afterAuth();
}

function doLogout() {
  Token.clear();
  renderAuthGate(true);
}

async function afterAuth() {
  hideAuthGate();
  // Подтянем профиль/роли (is_staff и т.п.) — можно использовать в UI.
  try {
    const meResp = await authFetch(AUTH.me);
    if (meResp.ok) {
      const me = await meResp.json();
      window.CURRENT_USER = me;
      document.getElementById("btn-auth").innerText = "Выйти";
      document.getElementById("btn-auth").onclick = doLogout;
    }
  } catch {}
  // Инициализируем остальной фронт
  if (window.UI && window.UI.init) await window.UI.init();
  if (window.WS && window.WS.reconnect) window.WS.reconnect();
}

function showAuthError(msg) {
  const e = document.getElementById("auth-error");
  e.textContent = (msg || "Auth error").slice(0, 300);
  e.style.display = "block";
}

function renderAuthGate(show) {
  const gate = document.getElementById("auth-gate");
  gate.style.display = show ? "grid" : "none";
  document.getElementById("btn-auth").innerText = show ? "Войти" : "Выйти";
  document.getElementById("btn-auth").onclick = show ? null : doLogout;
  // Прячем основное приложение, если не вошли
  document.querySelector(".wrap").style.display = show ? "none" : "grid";
}

function hideAuthGate() { renderAuthGate(false); }

window.addEventListener("DOMContentLoaded", () => {
  // кнопки форм
  document.getElementById("form-login")?.addEventListener("submit", doLogin);
  document.getElementById("form-register")?.addEventListener("submit", doRegister);
  // начальное состояние
  if (Token.isAuthed()) afterAuth();
  else renderAuthGate(true);
});

// экспорт
window.authFetch = authFetch;
window.Token = Token;
window.doLogout = doLogout;
