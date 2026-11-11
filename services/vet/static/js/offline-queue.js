(function () {
  var STORAGE_KEY = "anicar_offline_vaccinations";

  function loadQueue() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    } catch (e) {
      return [];
    }
  }

  function saveQueue(q) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(q));
    } catch (e) {}
  }

  function newUuid() {
    if (window.crypto && window.crypto.randomUUID) return window.crypto.randomUUID();
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
      var r = (Math.random() * 16) | 0;
      var v = c === "x" ? r : (r & 0x3) | 0x8;
      return v.toString(16);
    });
  }

  function updateUi() {
    var q = loadQueue();
    var banner = document.getElementById("offline-queue-banner");
    var countEl = document.getElementById("offline-queue-count");
    var netBadge = document.getElementById("net-status-badge");

    if (netBadge) {
      if (navigator.onLine) {
        netBadge.className = "tag ok";
        netBadge.textContent = netBadge.getAttribute("data-online-label") || "Online";
      } else {
        netBadge.className = "tag low";
        netBadge.textContent = netBadge.getAttribute("data-offline-label") || "Offline (Field Queue)";
      }
    }

    if (banner && countEl) {
      if (q.length > 0) {
        countEl.textContent = String(q.length);
        banner.style.display = "flex";
      } else {
        banner.style.display = "none";
      }
    }
  }

  function flushQueue() {
    if (!navigator.onLine) return;
    var q = loadQueue();
    if (!q.length) return;

    var item = q[0];
    var body = new URLSearchParams(item.fields);
    fetch(item.action || "/vet/vaccinations/new/", {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        "X-CSRFToken": item.csrf || "",
      },
      body: body.toString(),
      credentials: "same-origin",
    })
      .then(function (resp) {
        if (resp.ok || resp.redirected) {
          var current = loadQueue();
          current.shift();
          saveQueue(current);
          updateUi();
          if (current.length > 0) {
            flushQueue();
          }
        }
      })
      .catch(function () {});
  }

  document.addEventListener("DOMContentLoaded", function () {
    updateUi();
    window.addEventListener("online", function () {
      updateUi();
      flushQueue();
    });
    window.addEventListener("offline", updateUi);

    var syncBtn = document.getElementById("offline-sync-btn");
    if (syncBtn) {
      syncBtn.addEventListener("click", function () {
        flushQueue();
      });
    }

    var vf = document.getElementById("vf");
    if (vf) {
      vf.addEventListener("submit", function (e) {
        var btn = document.getElementById("submit-btn");
        if (!navigator.onLine) {
          e.preventDefault();
          var fd = new FormData(vf);
          var fields = {};
          fd.forEach(function (val, key) {
            fields[key] = val;
          });
          var q = loadQueue();
          q.push({
            action: vf.getAttribute("action") || window.location.pathname,
            csrf: fields.csrfmiddlewaretoken || "",
            fields: fields,
            queued_at: new Date().toISOString(),
          });
          saveQueue(q);

          var subInput = vf.querySelector('input[name="submission_id"]');
          if (subInput) subInput.value = newUuid();
          if (btn) {
            delete btn.dataset.sent;
            btn.disabled = false;
          }
          updateUi();
          return;
        }
        if (btn) {
          if (btn.dataset.sent) {
            e.preventDefault();
            return;
          }
          btn.dataset.sent = "1";
          setTimeout(function () {
            btn.disabled = true;
          }, 0);
        }
      });
    }
  });
})();
