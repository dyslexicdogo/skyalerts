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

    var SVG_NS = "http://www.w3.org/2000/svg";
  var W = 960;
  var H = 160;
  var PLOT_H = 140;

  function svgEl(tag, attrs) {
    var node = document.createElementNS(SVG_NS, tag);
    Object.keys(attrs).forEach(function (name) {
      node.setAttribute(name, String(attrs[name]));
    });
    return node;
  }

    function hourIndex(iso, firstMs) {
    return Math.round((Date.parse(iso) - firstMs) / 3600000);
  }

  function buildChart(key, alert, hours, readout) {
    var step = W / hours.length;
    function y(score) {
      var s = Math.max(0, Math.min(100, score));
      return PLOT_H - (s / 100) * PLOT_H;
    }
    var svg = svgEl("svg", {
      viewBox: "0 0 " + W + " " + H,
      role: "img",
      "aria-label": TITLES[key] + " score for the next " + Math.round(hours.length / 24) + " days",
      class: "chart",
    });

    hours.forEach(function (hour, i) {
      if (hour.is_night) {
        svg.appendChild(svgEl("rect", { class: "night", x: i * step, y: 0, width: step, height: PLOT_H }));
      }
      var when = new Date(hour.start);
      if (when.getHours() === 12) {
        var narrow = W < 500;
        var tick = svgEl("text", {
          class: "tick",
          x: (i + 0.5) * step,
          y: H - 2,
          "text-anchor": "middle"
        });
        var day = when.toLocaleDateString("en-GB", { weekday: "short" });
        tick.textContent = narrow ? day : day + " noon";
        svg.appendChild(tick);
      }
    });

    var firstMs = Date.parse(hours[0].start);
    (alert.periods || []).forEach(function (period) {
      var from = Math.max(0, hourIndex(period.start, firstMs));
      var to = Math.min(hours.length, hourIndex(period.end, firstMs));
      if (to > from) {
        svg.appendChild(svgEl("rect", { class: "window", x: from * step, y: 0, width: (to - from) * step, height: PLOT_H }));
      }
    });

    if (typeof alert.minimum_score === "number") {
      var level = y(alert.minimum_score);
      svg.appendChild(svgEl("line", { class: "threshold", x1: 0, x2: W, y1: level, y2: level }));
    }

    var run = [];
    function flush() {
      if (run.length === 1) run.push(run[0]); // a lone hour shows as a dot
      if (run.length > 1) {
        svg.appendChild(svgEl("polyline", { class: "score-line", points: run.join(" ") }));
      }
      run = [];
    }
    hours.forEach(function (hour, i) {
      var score = hour.scores[key];
      if (score === null || score === undefined) {
        flush();
      } else {
        run.push(((i + 0.5) * step).toFixed(1) + "," + y(score).toFixed(1));
      }
    });
    flush();
    var bestAt = {};
    (alert.periods || []).forEach(function (period) {
      var best = hourIndex(period.best_start, firstMs);
      if (best >= 0 && best < hours.length) {
        bestAt[best] = true;
        svg.appendChild(svgEl("circle", { class: "best-dot", cx: (best + 0.5) * step, cy: y(period.best_score), r: 5 }));
      }
    });

    hours.forEach(function (hour, i) {
      var score = hour.scores[key];
      var when = new Date(hour.start).toLocaleString("en-GB", { weekday: "short", hour: "2-digit", minute: "2-digit" });
      var text = when + ": " + (score === null || score === undefined ? "no score" : Math.round(score));
      if (bestAt[i]) text += " (best of window)";
      var hit = svgEl("rect", { class: "hit", x: i * step, y: 0, width: step, height: PLOT_H });
      var tip = svgEl("title", {});
      tip.textContent = text;
      hit.appendChild(tip);
      hit.addEventListener("click", function () { readout.textContent = text; });
      svg.appendChild(hit);
    });
    return svg;
  }


  function renderAlerts(alerts, hours) {
    var box = document.getElementById("alerts");
    box.replaceChildren();
    Object.keys(TITLES).forEach(function (key) {
      var alert = alerts[key];
      if (!alert) return;
      var card = el("section", "card");
      card.appendChild(el("h2", null, TITLES[key]));
      var text = alert.available ? alert.summary : "Not available right now";
      card.appendChild(el("p", "summary", text));
      if (alert.available && hours.length) {
        var readout = el("p", "readout");
        card.appendChild(buildChart(key, alert, hours, readout));
        card.appendChild(readout);
      }
      box.appendChild(card);
    });
  }

    function currentHour(hours) {
    var now = Date.now();
    for (var i = 0; i < hours.length; i++) {
      var start = Date.parse(hours[i].start);
      if (now >= start && now < start + 3600000) return hours[i];
    }
    return null;
  }

  function renderAuroraMap(hours) {
    var box = document.getElementById("aurora-map");
    box.replaceChildren();
    box.appendChild(el("h2", null, "Aurora map, next 30 minutes"));
    var hour = currentHour(hours);
    if (!hour) {
      box.appendChild(el("p", "summary", "The aurora map is unavailable right now."));
      return;
    }
    if (!hour.is_night) {
      box.appendChild(el("p", "summary", "It's daytime, the aurora map is hidden."));
      return;
    }
    var url = window.SKY_CONFIG.auroraImage;
    var img = document.createElement("img");
    img.className = "aurora-image";
    img.alt = "NOAA 30-minute aurora forecast map of the northern hemisphere";
    img.src = url;
    img.addEventListener("error", function () {
      img.replaceWith(el("p", "summary", "The map could not be loaded."));
    });
    box.appendChild(img);
    var link = el("a", null, "Open the NOAA aurora forecast");
    link.href = url;
    link.rel = "noopener noreferrer";
    var credit = el("p", "credit", "Source: NOAA Space Weather Prediction Center. ");
    credit.appendChild(link);
    box.appendChild(credit);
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
        renderAlerts(data.alerts || {}, data.hours || []);
        renderAuroraMap(data.hours || []);
        var problems = data.problems || [];
        showStatus(problems.length ? "Some forecast data is missing." : "");
        document.getElementById("updated").textContent =
          "Updated " + new Date(data.generated_at).toLocaleString("en-GB");
      })
      .catch(function (err) {
        console.error(err);
        showStatus("Could not load the forecast. Try again later.");
      });
  }

  load();
})();