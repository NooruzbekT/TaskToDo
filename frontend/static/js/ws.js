(function () {
  const dot = document.getElementById("ws-state");
  const setState = (ok) => {
    dot.classList.toggle("ok", !!ok);
    dot.classList.toggle("bad", !ok);
    document.getElementById("hdr-sub").innerText = ok ? "Realtime connected" : "Reconnecting…";
  };

function wsURL() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const token = localStorage.getItem("access");
  const q = token ? `?token=${encodeURIComponent(token)}` : "";
  return `${proto}://${location.host}/ws/tasks/${q}`;
}

window.WS = window.WS || {};
window.WS.reconnect = () => { try { socket?.close(); } catch {}; connect(); };
  let socket = null, retry = 0, pingInt = null;

  function connect() {
    try { socket?.close(); } catch (e) {}

    socket = new WebSocket(wsURL());
    window.WS = {
      sendSafe: (obj) => {
        if (socket && socket.readyState === 1) socket.send(JSON.stringify(obj));
      },
    };

    socket.onopen = () => {
      setState(true);
      retry = 0;

      WS.sendSafe({ type: "hello", page: "dashboard" });
      WS.sendSafe({ type: "visibility", active: !document.hidden });

      clearInterval(pingInt);
      pingInt = setInterval(() => WS.sendSafe({ type: "ping", ts: Date.now() }), 15000);
    };

    socket.onmessage = (ev) => {
      let data = {};
      try { data = JSON.parse(ev.data); } catch { return; }

      switch (data.type) {
        case "task_created":
        case "task_updated":
          window.UI.upsertTask(data.payload);
          window.UI.notify({ level: "info", title: "Задача обновлена", text: data.payload.title || "" });
          window.UI.toast("Обновление задач в реальном времени");
          break;
        case "task_deleted":
          window.UI.removeTask(data.id);
          window.UI.notify({ level: "warn", title: "Задача удалена", text: `ID ${data.id}` });
          break;
        case "notification":
          window.UI.notify({ level: data.level || "info", title: data.title || "Уведомление", text: data.text || "" });
          window.UI.toast(data.title || "Уведомление");
          break;
        case "pong":
          // ok
          break;
        default:
          // на будущее: batch, counters, etc.
          break;
      }
    };

    socket.onclose = () => {
      setState(false);
      clearInterval(pingInt);
      const delay = Math.min(10000, 500 * Math.pow(2, retry++));
      setTimeout(connect, delay);
    };

    socket.onerror = () => {
      try { socket.close(); } catch (e) {}
    };
  }

  window.addEventListener("DOMContentLoaded", connect);
})();
