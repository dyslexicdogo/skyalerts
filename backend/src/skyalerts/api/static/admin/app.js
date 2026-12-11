"use strict";

(function () {
  const app = document.getElementById("app");
  const url = document.body.dataset.api;

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  function has(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  // A saved null is a real value (it removes a limit), so show it explicitly.
  function show(value) {
    return value === null ? "null (no limit)" : JSON.stringify(value);
  }

  function formatValue(key, value) {
    if (key === "location" && value && typeof value === "object") {
      const n = (x) => (typeof x === "number" ? x.toFixed(3) : String(x));
      return "Lat: " + n(value.lat) + ", Lon: " + n(value.lon) + ", Time zone: " + value.tz;
    }
    return show(value);
  }

  function cell(source, key, extraClass) {
    return has(source, key)
      ? el("td", formatValue(key, source[key]), extraClass)
      : el("td", "\u2014", "muted");
  }

    async function describeFailure(response) {
    try {
      const body = await response.json();
      if (Array.isArray(body.errors) && body.errors.length) {
        return body.errors
          .map((e) =>
            e.key && !e.message.startsWith(e.key)
              ? e.key + ": " + e.message
              : e.message
          )
          .join("; ");
      }
      if (typeof body.detail === "string") return body.detail;
      if (typeof body.message === "string") return body.message;
    } catch (err) {
      // body was not JSON; fall through
    }
    return "HTTP " + response.status;
  }

    // Section and label for a key. Falls back to Other plus the raw key if the API sent none.
  function describe(state, key) {
    const info = state.labels && state.labels[key];
    return info || { section: "Other", label: key, order: [9, 0, key, 0, ""] };
  }

  // Compare the order arrays element by element (numbers and strings both occur).
  function compareOrder(a, b) {
    for (let i = 0; i < Math.max(a.length, b.length); i += 1) {
      if (a[i] === b[i]) continue;
      return a[i] < b[i] ? -1 : 1;
    }
    return 0;
  }

  async function revertSetting(key, button, status) {
    status.className = "status";
    status.textContent = "";
    button.disabled = true;
    try {
      const response = await fetch(url + "/" + encodeURIComponent(key), {
        method: "DELETE",
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) {
        status.className = "status error";
        status.textContent = "Not reverted: " + (await describeFailure(response));
        return;
      }
      render(await response.json(), "Reverted " + key + " to its default.");
    } catch (err) {
      status.className = "status error";
      status.textContent = "Could not revert: " + err.message;
    } finally {
      button.disabled = false;
    }
  }

  function render(state, message) {
    const keys = Array.from(
      new Set([
        ...Object.keys(state.defaults),
        ...Object.keys(state.overrides),
        ...Object.keys(state.effective),
      ])
    ).sort();

    const status = el("p", message || "", "status");

        const fields = {};
    const bySection = new Map();
    for (const key of keys) {
      const info = describe(state, key);
      if (!bySection.has(info.section)) {
        bySection.set(info.section, { order: info.order, rows: [] });
      }
      bySection.get(info.section).rows.push({ key, info });
    }
    const sections = Array.from(bySection.entries()).sort((a, b) =>
      compareOrder(a[1].order, b[1].order)
    );

    function buildRow(key, info) {
      const overridden = has(state.overrides, key);
      const initial = overridden
        ? JSON.stringify(state.overrides[key])
        : has(state.effective, key)
        ? JSON.stringify(state.effective[key])
        : "";

      const errorNode = el("div", "", "error");
      const inputCell = el("td");

      if (key === "location") {
        let loc = {};
        try { loc = JSON.parse(initial || "{}"); } catch (err) { /* leave blank */ }
        const part = (label, value, type) => {
          const i = el("input");
          i.type = type;
          if (type === "number") i.step = "any";
          i.value = value ?? "";
          i.spellcheck = false;
          const wrap = el("label", label);
          wrap.append(i);
          inputCell.append(wrap);
          return i;
        };
        const latIn = part("Latitude", loc.lat, "number");
        const lonIn = part("Longitude", loc.lon, "number");
        const tzIn = part("Time zone", loc.tz, "text");
        inputCell.append(errorNode);

        const compose = () =>
          JSON.stringify({
            lat: Number(latIn.value),
            lon: Number(lonIn.value),
            tz: tzIn.value.trim(),
          });
        const check = () => {
          const lat = Number(latIn.value);
          const lon = Number(lonIn.value);
          if (latIn.value.trim() === "" || !(lat >= -90 && lat <= 90)) return "Latitude must be between -90 and 90.";
          if (lonIn.value.trim() === "" || !(lon >= -180 && lon <= 180)) return "Longitude must be between -180 and 180.";
          if (tzIn.value.trim() === "") return "Enter a time zone, e.g. Europe/London.";
          return "";
        };
        fields[key] = {
          input: { get value() { return compose(); } },
          errorNode,
          initial: compose(),
          check,
        };
      } else {
        const input = el("input");
        input.type = "text";
        input.value = initial;
        input.spellcheck = false;
        input.setAttribute("aria-label", "New value for " + info.label);
        inputCell.append(input, errorNode);
        fields[key] = { input, errorNode, initial };
      }

      if (overridden) {
        const revert = el("button", "Revert");
        revert.type = "button";
        revert.setAttribute("aria-label", "Revert " + info.label + " to its default");
        revert.addEventListener("click", () => revertSetting(key, revert, status));
        inputCell.append(revert);
      }

      const name = el("td", info.label, overridden ? "overridden" : "");
      name.title = key; // the raw key stays one hover away
      const row = el("tr");
      row.append(name);
      row.append(cell(state.defaults, key, "muted"));
      row.append(cell(state.effective, key, ""));
      row.append(inputCell);
      return row;
    }

    const blocks = [];
    for (const [section, group] of sections) {
      group.rows.sort((a, b) => compareOrder(a.info.order, b.info.order));

      const head = el("tr");
      for (const title of ["Setting", "Default", "Current", "Update"]) {
        head.append(el("th", title));
      }
      const thead = el("thead");
      thead.append(head);
      const tbody = el("tbody");
      for (const { key, info } of group.rows) tbody.append(buildRow(key, info));

      const table = el("table");
      table.append(thead, tbody);
      const block = el("div", "", section === "General" ? "section section-general" : "section");
      block.append(el("h2", section), table);
      blocks.push(block);
    }

    const save = el("button", "Save changes");
    save.type = "button";
    save.addEventListener("click", () => saveChanges(fields, save, status));

    const grid = el("div", "", "sections");
    grid.append(...blocks);
    app.replaceChildren(el("h1", "Sky alerts settings"), grid, save, status);
  }

  function clearErrors(fields) {
    for (const key of Object.keys(fields)) fields[key].errorNode.textContent = "";
  }

  async function saveChanges(fields, button, status) {
    clearErrors(fields);
    status.className = "status";
    status.textContent = "";

    const changes = {};
    let localErrors = 0;
    for (const [key, field] of Object.entries(fields)) {
      const text = field.input.value.trim();
      if (text === field.initial) continue;
      if (field.check) {
        const msg = field.check();
        if (msg) {
          field.errorNode.textContent = msg;
          localErrors += 1;
          continue;
        }
      }
      if (text === "") {
        field.errorNode.textContent = 'Enter a JSON value, e.g. 5, "text", true or null.';
        localErrors += 1;
        continue;
      }
      try {
        changes[key] = JSON.parse(text);
      } catch (err) {
        field.errorNode.textContent = "Not valid JSON: strings need double quotes.";
        localErrors += 1;
      }
    }

    if (localErrors > 0) {
      status.className = "status error";
      status.textContent = "Fix the errors shown, then save again.";
      return;
    }
    if (Object.keys(changes).length === 0) {
      status.textContent = "Nothing to change.";
      return;
    }

    button.disabled = true;
    try {
      const response = await fetch(url, {
        method: "PUT",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ changes }),
      });

      if (response.status === 422) {
        const body = await response.json();
        const unplaced = [];
        for (const item of body.errors || []) {
          if (has(fields, item.key)) fields[item.key].errorNode.textContent = item.message;
          else unplaced.push(item.key + ": " + item.message);
        }
        status.className = "status error";
        status.textContent = "Not saved: fix the errors shown." +
          (unplaced.length ? " " + unplaced.join("; ") : "");
        return;
      }
      if (!response.ok) throw new Error("HTTP " + response.status);

      const count = Object.keys(changes).length;
      render(await response.json(), "Saved " + count + (count === 1 ? " setting." : " settings."));
    } catch (err) {
      status.className = "status error";
      status.textContent = "Could not save: " + err.message;
    } finally {
      button.disabled = false;
    }
  }

  async function load() {
    try {
      const response = await fetch(url, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (!response.ok) throw new Error("HTTP " + response.status);
      render(await response.json());
    } catch (err) {
      console.error(err);
      app.replaceChildren(el("p", "Could not load settings: " + err.message, "error"));
    }
  }

  load();
})();