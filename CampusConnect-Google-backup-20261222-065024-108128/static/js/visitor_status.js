(() => {
  const messages = {
    "Pending": "Waiting for an authorized security officer to review your request.",
    "Approved": "Approved. Show your pass at the gate for check-in.",
    "Rejected": "Entry denied. Contact campus security for assistance.",
    "Checked In": "Check-in recorded. Follow campus guidance.",
    "Checked Out": "Your visit has ended. Thank you for visiting."
  };
  const watchers = new WeakMap();
  window.watchVisitorStatus = (element, url) => {
    if (!element || !url) return;
    const existing = watchers.get(element);
    if (existing) {
      clearTimeout(existing.timer);
      existing.stopped = true;
    }
    const watcher = {stopped: false, timer: null};
    watchers.set(element, watcher);
    async function readStatus() {
      try {
        const response = await fetch(url, {cache: "no-store", credentials: "same-origin"});
        if (watcher.stopped) return;
        if (response.status === 404 || response.status === 403) {
          element.textContent = "UNAVAILABLE";
          const message = document.getElementById("status-message");
          if (message) message.textContent = "This browser no longer has access to this pass.";
          return;
        }
        if (response.ok) {
          const result = await response.json();
          if (watcher.stopped) return;
          element.textContent = result.status.toUpperCase();
          const message = document.getElementById("status-message");
          if (message) message.textContent = messages[result.status] || "Contact security for assistance.";
          if (["Rejected", "Checked Out"].includes(result.status)) return;
        }
      } catch (error) {
        // Retain the last known status during temporary network failure.
      }
      if (!watcher.stopped) watcher.timer = setTimeout(readStatus, 3000);
    }
    readStatus();
  };
  document.querySelectorAll("[data-status-url]").forEach(el => window.watchVisitorStatus(el, el.dataset.statusUrl));
})();
