"use strict";

const byId = (id) => document.getElementById(id);
const whole = new Intl.NumberFormat("en-US");

// Text always goes in through textContent, so nothing from the source page is run as markup.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function svg(tag, attributes = {}, text) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (text !== undefined) node.textContent = text;
  return node;
}

const millions = (gallons) => `${(gallons / 1e6).toFixed(1)} million gal`;

function change(gallons) {
  if (gallons === 0) return "No change";
  return `${gallons > 0 ? "▲ Up" : "▼ Down"} ${millions(Math.abs(gallons))}`;
}

const when = (iso) => new Date(iso).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });

// The town's two tables name things differently, e.g. "Total System" and "Total Reservoir System".
const plainName = (name) => name.toLowerCase().replace(/\b(reservoir|system)\b/g, "").replace(/\s+/g, " ").trim();
// Date ranges come wrapped in brackets on the town's page.
const weekLabel = (range) => range.replace(/^\((.*)\)$/, "$1");

// Only the last day of the week fits under the chart on a narrow phone.
const endDate = (week) => week.split(" - ").at(-1);

// The town's own percentage when the page gives one, otherwise worked out from the gallons.
function percentFull(reading, entry) {
  const level = reading.water_levels?.find((row) => plainName(row.water_system) === plainName(entry.water_system));
  if (level?.current_percent != null) return level.current_percent;
  return entry.maximum_capacity_gallons ? (100 * entry.current_volume_gallons) / entry.maximum_capacity_gallons : null;
}

const isTotal = (entry) => entry.water_system.toLowerCase().startsWith("total");
const formatPercent = (value) => (value == null ? "—" : `${value.toFixed(1)}%`);

// Green above 75% full, red below 50%, yellow from 50% to 75%. Rounded first, so the color matches the figure shown.
function levelColor(percent) {
  const shown = Number(percent.toFixed(1));
  if (shown > 75) return "high";
  return shown < 50 ? "low" : "medium";
}

function meter(name, percent) {
  const fill = el("div");
  fill.style.width = `${Math.min(Math.max(percent ?? 0, 0), 100)}%`;
  const bar = el("div", { className: percent == null ? "meter" : `meter ${levelColor(percent)}` }, fill);
  bar.setAttribute("role", "img");
  bar.setAttribute("aria-label", `${name}: ${formatPercent(percent)} full`);
  return bar;
}

const fact = (label, value) => el("div", {}, el("dt", { textContent: label }), el("dd", { textContent: value }));

function restrictionText(value) {
  if (value == null) return "Not reported";
  if (value.toLowerCase() === "yes") return "⚠ In effect";
  if (value.toLowerCase() === "no") return "✓ None";
  return value;
}

function renderSummary(reading, total) {
  const percent = percentFull(reading, total);
  const storage = reading.storage_capacity;
  const facts = el("dl", { className: "facts" },
    fact("Since last week", change(total.change_from_last_week_gallons)),
    fact("Since this week last year", change(total.change_from_last_year_gallons)),
    fact("Water use restrictions", restrictionText(reading.water_use_restrictions?.current ?? null)),
  );
  if (storage?.current_days != null) {
    const use = storage.current_daily_use_mgd == null ? "" : ` at ${storage.current_daily_use_mgd} million gal a day`;
    facts.append(fact("Days of storage", `${Math.round(storage.current_days)} days${use}`));
  }
  byId("summary").replaceChildren(
    el("h2", { textContent: total.water_system }),
    el("div", { className: "hero" },
      el("strong", { textContent: formatPercent(percent) }),
      el("span", { textContent: "full" }),
      el("span", { className: "muted", textContent: `${millions(total.current_volume_gallons)} of ${millions(total.maximum_capacity_gallons)}` }),
    ),
    meter(total.water_system, percent),
    facts,
  );
}

function reservoirCard(reading, entry) {
  const percent = percentFull(reading, entry);
  return el("section", { className: "card" },
    el("h2", { textContent: entry.water_system }),
    el("div", {}, el("span", { className: "percent", textContent: formatPercent(percent) }), " full"),
    meter(entry.water_system, percent),
    el("dl", { className: "rows" },
      fact("Now", `${whole.format(entry.current_volume_gallons)} gal`),
      fact("Maximum", `${whole.format(entry.maximum_capacity_gallons)} gal`),
      fact("Last week", `${whole.format(entry.last_week_volume_gallons)} gal`),
      fact("Since last week", change(entry.change_from_last_week_gallons)),
      fact("Same week last year", `${whole.format(entry.volume_last_year_gallons)} gal`),
      fact("Since last year", change(entry.change_from_last_year_gallons)),
    ),
  );
}

function renderHistory(readings) {
  // The API lists newest first; the chart runs left to right, oldest first.
  const points = readings
    .map((reading) => {
      const total = reading.entries.find(isTotal);
      return total && { week: weekLabel(reading.current_volume_date_range), percent: percentFull(reading, total) };
    })
    .filter((point) => point && point.percent != null)
    .reverse();

  if (points.length < 2) {
    byId("chart").replaceChildren(el("p", { className: "muted", textContent: "The chart appears once two weekly readings have been saved." }));
    return;
  }

  const width = Math.max(byId("chart").clientWidth, 260);
  const height = 220;
  const left = 40;
  const right = width - 8;
  const top = 8;
  const bottom = height - 24;
  const x = (i) => left + 8 + (i * (right - left - 16)) / (points.length - 1);
  const y = (percent) => bottom - (Math.min(percent, 100) / 100) * (bottom - top);
  const describe = (point) => `${point.week}: ${formatPercent(point.percent)} full`;

  const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Percent full of the total system by week. The table below lists the values." });
  for (const tick of [0, 25, 50, 75, 100]) {
    chart.append(
      svg("line", { class: "axis", x1: left, x2: right, y1: y(tick), y2: y(tick) }),
      svg("text", { x: left - 6, y: y(tick) + 4, "text-anchor": "end" }, `${tick}%`),
    );
  }
  chart.append(
    svg("text", { x: left, y: height - 4 }, endDate(points[0].week)),
    svg("text", { x: right, y: height - 4, "text-anchor": "end" }, endDate(points.at(-1).week)),
    svg("polyline", { class: "line", points: points.map((p, i) => `${x(i)},${y(p.percent)}`).join(" ") }),
  );

  const caption = el("figcaption", { textContent: describe(points.at(-1)) });
  const slot = (right - left) / points.length;
  points.forEach((point, i) => {
    const hit = svg("rect", { class: "hit", x: x(i) - slot / 2, y: top, width: slot, height: bottom - top });
    hit.append(svg("title", {}, describe(point)));
    for (const type of ["pointerenter", "click"]) hit.addEventListener(type, () => { caption.textContent = describe(point); });
    // Dots are skipped once they would run into each other.
    if (slot > 14 || i === points.length - 1) chart.append(svg("circle", { class: "dot", cx: x(i), cy: y(point.percent), r: 5 }));
    chart.append(hit);
  });

  const table = el("table", {},
    el("thead", {}, el("tr", {}, el("th", { textContent: "Week" }), el("th", { textContent: "Total full" }))),
    el("tbody", {}, ...[...points].reverse().map((p) => el("tr", {}, el("td", { textContent: p.week }), el("td", { textContent: formatPercent(p.percent) })))),
  );
  byId("chart").replaceChildren(
    el("figure", {}, chart, caption),
    el("details", {}, el("summary", { textContent: "Show as table" }), table),
  );
}

function showNotice(text) {
  byId("notice").textContent = text;
  byId("notice").hidden = !text;
}

function renderReading(reading, savedOnDevice) {
  const total = reading.entries.find(isTotal);
  byId("week").textContent = `Week of ${weekLabel(reading.current_volume_date_range)}`;
  byId("summary").hidden = !total;
  if (total) renderSummary(reading, total);
  // The twisty keeps its open or closed state across refreshes, since only its contents are replaced.
  const sources = reading.entries.filter((e) => e !== total);
  byId("sources").hidden = !sources.length;
  if (!total) byId("sources").open = true;
  byId("sources-title").textContent = `Individual sources: ${sources.map((e) => e.water_system).join(", ")}`;
  byId("reservoirs").replaceChildren(...sources.map((e) => reservoirCard(reading, e)));

  const source = el("a", { textContent: "Town of Rockport water system page", rel: "noopener" });
  if (reading.source_url.startsWith("https://")) source.href = reading.source_url;
  byId("source").replaceChildren("Source: ", source, `. Figures fetched ${when(reading.retrieved_at)}.`);

  const fetched = `These figures were fetched ${when(reading.retrieved_at)}.`;
  if (savedOnDevice) showNotice(`Can't get new figures right now, so this is the copy saved on this device. ${fetched}`);
  else if (reading.stale_reason === "source_unreadable") showNotice(`The town's page couldn't be read. ${fetched}`);
  else if (reading.stale) showNotice(`The town's page couldn't be reached. ${fetched}`);
  else showNotice("");

  byId("content").hidden = false;
}

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url} returned ${response.status}`);
  return { body: await response.json(), savedOnDevice: response.headers.has("X-Saved-On-Device") };
}

let readings = [];
let loading = false;

async function load() {
  if (loading) return;
  loading = true;
  byId("refresh").disabled = true;
  try {
    const { body, savedOnDevice } = await getJson("api/water-system/capacity");
    renderReading(body, savedOnDevice);
    try {
      readings = (await getJson("api/water-system/history?limit=52")).body.readings;
      byId("history").hidden = false;
      renderHistory(readings);
    } catch (error) {
      console.warn(error);
      byId("history").hidden = true;
    }
  } catch (error) {
    console.warn(error);
    showNotice(byId("content").hidden
      ? "Water levels can't be loaded right now. Check your connection and try Refresh."
      : "Couldn't refresh. The figures below are from the last successful load.");
  } finally {
    byId("loading").hidden = true;
    byId("refresh").disabled = false;
    loading = false;
  }
}

byId("refresh").addEventListener("click", load);
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") load(); });

let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => { if (readings.length) renderHistory(readings); }, 150);
});

// Chrome, Edge and Android offer installing through this event; iOS has no such event.
let installPrompt;
window.addEventListener("beforeinstallprompt", (event) => {
  event.preventDefault();
  installPrompt = event;
  byId("install").hidden = false;
});
byId("install").addEventListener("click", async () => {
  byId("install").hidden = true;
  await installPrompt?.prompt();
});
const isIos = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
byId("ios-hint").hidden = !isIos || matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;

if ("serviceWorker" in navigator) {
  // Wait for the worker on a first visit, so this load's figures are already saved for offline use.
  navigator.serviceWorker.register("sw.js")
    .then(() => navigator.serviceWorker.ready)
    .then(() => (navigator.serviceWorker.controller ? null : new Promise((resolve) => {
      navigator.serviceWorker.addEventListener("controllerchange", resolve, { once: true });
      setTimeout(resolve, 2000);
    })))
    .catch((error) => console.warn(error))
    .finally(load);
} else {
  load();
}
