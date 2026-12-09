(function () {
  "use strict";

  var TITLES = {
    sun_bathing: "Sun bathing",
    stargazing: "Stargazing",
    aurora: "Aurora",
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function renderAlerts(alerts) {
    var box = document.getElementById("alerts");
    box.replaceChildren();
    Object.keys(TITLES).forEach(function (key) {
      var alert = alerts[key];
      if (!alert) return;
      var card = el("section", "card");
      card.appendChild(el("h2", null, TITLES[key]));
      var text = alert.available ? alert.summary : "Not available right now";
      card.appendChild(el("p", "summary", text));
      box.appendChild(card);
    });
  }

  function showStatus(message) {
    document.getElementById("status").textContent = message;
  }

  function load() {
    var url = window.SKY_CONFIG.apiBase.replace(/\/$/, "") + "/api/sky";
    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (response) {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(function (data) {
        renderAlerts(data.alerts || {});
        var problems = data.problems || [];
        showStatus(problems.length ? "Some forecast data is missing." : "");
        document.getElementById("updated").textContent =
          "Updated " + new Date(data.generated_at).toLocaleString("en-GB");
      })
      .catch(function () {
        showStatus("Could not load the forecast. Try again later.");
      });
  }

  load();
})();