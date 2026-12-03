// Theme toggle (remembers choice)
const root = document.documentElement;
try { const t = localStorage.getItem("theme"); if (t) root.dataset.theme = t; } catch {}
document.getElementById("theme-toggle")?.addEventListener("click", () => {
  const dark = getComputedStyle(root).getPropertyValue("--bg").trim() === "#000";
  const next = dark ? "light" : "dark";
  root.dataset.theme = next;
  try { localStorage.setItem("theme", next); } catch {}
});

// api_status widget: calls the endpoint and prints the JSON
document.querySelectorAll("[data-api-status]").forEach((el) => {
  const out = el.querySelector(".widget-out");
  el.querySelector("button").addEventListener("click", async () => {
    out.textContent = "Loading...";
    try {
      const res = await fetch(el.dataset.apiStatus);
      out.textContent = JSON.stringify(await res.json(), null, 2);
    } catch (e) {
      out.textContent = "Request failed: " + e.message;
    }
  });
});