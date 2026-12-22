(() => {
  const messages = {
    "Pending": "Waiting for security approval. Keep this page open; your navigation map will open automatically.",
    "Approved": "Approved! Your navigation map is ready. Show your pass at the gate for check-in.",
    "Rejected": "Entry denied. Contact campus security for assistance.",
    "Checked In": "Check-in recorded. Your navigation map is ready.",
    "Checked Out": "Your visit has ended. Thank you for visiting."
  };
  let current = null;
  let opening = false;
  function stop(watcher) {
    if (!watcher) return;
    watcher.stopped = true;
    clearTimeout(watcher.timer);
  }
  window.watchVisitorStatus = (element, url) => {
    if (!element || !url) return;
    stop(current);
    opening = false;
    const watcher = {stopped: false, timer: null};
    current = watcher;
    const card = element.closest(".pass-card");
    const cardLink = card?.querySelector("[data-approved-route]");
    const statusLink = document.getElementById("my-route-link");
    const message = document.getElementById("status-message");
    function setLink(routeUrl) {
      if (statusLink) statusLink.style.display = routeUrl ? "" : "none";
      if (cardLink) {
        if (routeUrl) cardLink.href = routeUrl;
        else cardLink.removeAttribute("href");
        cardLink.hidden = !routeUrl;
        cardLink.style.display = routeUrl ? "" : "none";
      }
    }
    async function readStatus() {
      try {
        const response = await fetch(url, {cache:"no-store",credentials:"same-origin"});
        if (watcher.stopped || opening) return;
        if (response.status === 404 || response.status === 403) {
          element.textContent = "UNAVAILABLE";
          setLink(null);
          if (message) message.textContent = "This browser no longer has access to this pass.";
          stop(watcher);
          return;
        }
        if (response.ok) {
          const result = await response.json();
          if (watcher.stopped || opening) return;
          element.textContent = result.status.toUpperCase();
          // The authorized server supplies a same-origin route only after approval.
          const routeUrl = ["Approved","Checked In"].includes(result.status) &&
            typeof result.route_url === "string" &&
            result.route_url.startsWith("/visitor/route/") ? result.route_url : null;
          setLink(routeUrl);
          if (message) message.textContent = messages[result.status] || "Contact security for assistance.";
          if (routeUrl && element.dataset.autoNavigation !== "false") {
            // This is same-tab navigation, not a popup. The route itself rechecks
            // ownership and approval on the server, and never needs officer access.
            opening = true;
            stop(watcher);
            window.location.replace(routeUrl);
            return;
          }
          if (["Rejected","Checked Out"].includes(result.status)) {
            stop(watcher);
            return;
          }
        }
      } catch(error) {
        if (watcher.stopped) return;
        if (message) message.textContent = "Unable to refresh status. Retrying automatically...";
      }
      if (!watcher.stopped) watcher.timer = setTimeout(readStatus, 2000);
    }
    readStatus();
  };
  document.querySelectorAll("[data-status-url]").forEach(el => window.watchVisitorStatus(el,el.dataset.statusUrl));
})();
