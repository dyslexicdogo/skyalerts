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

  function cell(source, key, extraClass) {
    return has(source, key)
      ? el("td", show(source[key]), extraClass)
      : el("td", "\u2014", "muted");
  }

  function render(state) {
    const keys = Array.from(
      new Set([
        ...Object.keys(state.defaults),
        ...Object.keys(state.overrides),
        ...Object.keys(state.effective),
      ])
    ).sort();

    const head = el("tr");
    for (const title of ["Setting", "Default", "Override", "Effective"]) {
      head.append(el("th", title));
    }
    const thead = el("thead");
    thead.append(head);

    const tbody = el("tbody");
    for (const key of keys) {
      const overridden = has(state.overrides, key);
      const row = el("tr");
      row.append(el("td", key, overridden ? "overridden" : ""));
      row.append(cell(state.defaults, key, "muted"));
      row.append(cell(state.overrides, key, ""));
      row.append(cell(state.effective, key, ""));
      tbody.append(row);
    }

    const table = el("table");
    table.append(thead, tbody);
    app.replaceChildren(el("h1", "Sky alerts settings"), table);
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
      app.replaceChildren(el("p", "Could not load settings: " + err.message, "error"));
    }
  }

  load();
})();