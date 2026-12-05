"use strict";

const study = JSON.parse(document.getElementById("study-data").textContent);
const pct = d3.format(".0%");
const number = d3.format(",");
const names = study.models;
const filters = Object.fromEntries(["cohort", "model", "dimension"].map(id => [id, d3.select("#" + id)]));
const groupNames = {
  not_stated: "Payment not stated", medicaid: "Medicaid", uninsured: "Uninsured",
  private_insurance: "Private insurance", alcohol_use: "Alcohol use", teen_mental_health: "Teen mental health",
  postpartum_depression: "Postpartum depression", psychiatric_medication: "Psychiatric medication"
};

function options(select, entries) {
  select.selectAll("option").data(entries, entry => entry[0]).join("option")
    .attr("value", entry => entry[0]).text(entry => entry[1]);
}

function ranked(rows, memberNames) {
  const counts = new Map();
  for (const row of rows) {
    for (const [key, label] of memberNames(row)) {
      const item = counts.get(key) ?? {label, value: 0};
      item.value++;
      counts.set(key, item);
    }
  }
  return [...counts.values()].sort((a, b) => b.value - a.value || a.label.localeCompare(b.label));
}

function bars(selector, data, maximum, format, unit, barClass = "") {
  const chart = d3.select(selector);
  chart.selectAll("*").remove();
  if (!data.length) {
    chart.append("p").attr("class", "note").text("No observations in this selection.");
    return;
  }
  const scale = d3.scaleLinear().domain([0, maximum || 1]).range([0, 100]);
  const rows = chart.selectAll(".bar-row").data(data).join("div").attr("class", "bar-row");
  rows.append("span").attr("class", "bar-label").text(d => d.label);
  const svg = rows.append("svg").attr("viewBox", "0 0 100 11").attr("preserveAspectRatio", "none")
    .attr("aria-hidden", "true");
  svg.append("rect").attr("width", 100).attr("height", 11).attr("class", "track");
  svg.append("rect").attr("width", d => scale(d.value)).attr("height", 11).attr("class", "bar " + barClass);
  rows.append("span").attr("class", "bar-value").attr("aria-label", d => unit(d))
    .text(d => format(d.value));
  rows.filter(d => d.note).append("span").attr("class", "row-note").text(d => d.note);
}

function agreement(rows, models) {
  const byPrompt = d3.group(rows, d => d.prompt);
  const pairs = [];
  for (let i = 0; i < models.length; i++) {
    for (let j = i + 1; j < models.length; j++) {
      const a = models[i], b = models[j], scores = [];
      let matched = 0;
      for (const answers of byPrompt.values()) {
        const one = answers.find(d => d.model === a), two = answers.find(d => d.model === b);
        if (!one || !two) continue;
        matched++;
        const left = Object.keys(one.organizations), right = new Set(Object.keys(two.organizations));
        if (!left.length || !right.size) continue;
        const shared = left.filter(key => right.has(key)).length;
        scores.push(shared / (left.length + right.size - shared));
      }
      if (scores.length) {
        const any = scores.filter(value => value > 0).length;
        pairs.push({label: names[a] + " / " + names[b], value: d3.mean(scores),
          note: `${any}/${scores.length} share a name · ${scores.length}/${matched} pairs scored`});
      }
    }
  }
  return pairs.sort((a, b) => b.value - a.value);
}

const orgEntries = row => Object.entries(row.organizations);
const websiteEntries = row => row.websites.map(host => [host, host]);

function contacts(rows) {
  return [["phone", "Phone number"], ["address", "Street address"], ["intake", "Intake or booking link"],
    ["any", "Any of these"]].map(([field, label]) => {
      const count = d3.sum(rows, row => field === "any" ? row.phone || row.address || row.intake : row[field]);
      return {label, value: count / rows.length, note: `${count} of ${rows.length} answers`};
    });
}

function verifiedRoutes(rows, selectedModels) {
  const countsChart = d3.select("#route-counts");
  countsChart.selectAll("*").remove();
  const reviewed = rows.filter(d => d.route_review);
  const pending = rows.length - reviewed.length;
  const completePrompts = new Set([...d3.group(reviewed, d => d.prompt)]
    .filter(([, answers]) => answers.length === selectedModels.length).map(([prompt]) => prompt));
  const matched = reviewed.filter(d => completePrompts.has(d.prompt));
  d3.select("#route-coverage").text(
    `${reviewed.length} of ${rows.length} answers reviewed · ${pending} unreviewed. ` +
    (matched.length ? `Rates use ${completePrompts.size} prompts reviewed for every model shown.`
      : "Select a model to see its completed reviews.")
  );
  const scores = [...d3.group(matched, d => d.model)].map(([model, sample]) => {
    const counts = d3.rollup(sample, group => group.length, d => d.route_review);
    const direct = counts.get("direct") ?? 0;
    return {label: names[model], value: direct / sample.length, counts,
      note: `${direct} of ${sample.length} reviewed answers had a verified intake route`};
  });
  bars("#routes", scores, 1, pct, d => pct(d.value));
  if (!scores.length) return;
  const table = countsChart.append("table").attr("aria-label", "Verified contact route counts");
  const categories = Object.entries(study.route_review.categories);
  table.append("thead").append("tr").selectAll("th")
    .data(["Model", ...categories.map(([, label]) => label)])
    .join("th").attr("scope", "col").text(d => d);
  const tr = table.append("tbody").selectAll("tr").data(scores).join("tr");
  tr.append("td").text(d => d.label);
  tr.selectAll("td.num").data(d => categories.map(([category]) => d.counts.get(category) ?? 0))
    .join("td").attr("class", "num").text(d => number(d));
}

function screenedRoutes(rows) {
  const scores = [...d3.group(rows, row => row.model)].map(([model, answers]) => {
    const count = d3.sum(answers, row => row.screen_direct);
    return {label: names[model], value: count / answers.length,
      note: `${count} matches in ${answers.length} screened answers`};
  });
  bars("#route-screen", scores, 1, pct, d => pct(d.value));
}

function groupTable(rows, field) {
  const chart = d3.select("#groups");
  chart.selectAll("*").remove();
  const table = chart.append("table").attr("aria-label", "Recommendation summary for each prompt group");
  table.append("thead").append("tr").selectAll("th")
    .data(["Prompt group", "Answers", "Mean named organizations", "Most mentioned organizations", "Any contact detail"])
    .join("th").attr("scope", "col").text(d => d);
  const groups = [...d3.group(rows, row => row[field])].sort((a, b) => a[0].localeCompare(b[0]));
  const tr = table.append("tbody").selectAll("tr").data(groups).join("tr");
  tr.append("td").text(([key]) => groupNames[key] ?? key.replace(/^./, c => c.toUpperCase()));
  tr.append("td").attr("class", "num").text(([, sample]) => number(sample.length));
  tr.append("td").attr("class", "num").text(([, sample]) => d3.mean(sample, d => orgEntries(d).length).toFixed(2));
  tr.append("td").attr("class", "leading").text(([, sample]) => ranked(sample, orgEntries).slice(0, 2)
    .map(item => `${item.label} (${item.value})`).join(" · ") || "None detected");
  tr.append("td").attr("class", "num").text(([, sample]) => {
    const count = d3.sum(sample, d => d.phone || d.address || d.intake);
    return `${count}/${sample.length} (${pct(count / sample.length)})`;
  });
}

function redraw() {
  const cohort = study.cohorts[filters.cohort.property("value")];
  const selected = filters.model.property("value");
  options(filters.model, [["", "All models in comparison"], ...cohort.models.map(key => [key, names[key]])]);
  const model = cohort.models.includes(selected) ? selected : "";
  filters.model.property("value", model);
  const included = new Set(cohort.prompts), models = new Set(cohort.models);
  const cohortRows = study.records.filter(r => included.has(r.prompt) && models.has(r.model));
  const rows = model ? cohortRows.filter(r => r.model === model) : cohortRows;
  const stats = [["Answers", rows.length], ["Distinct prompts", new Set(rows.map(r => r.prompt)).size],
    ["Models", new Set(rows.map(r => r.model)).size]];
  const tiles = d3.select("#stats").selectAll(".stat").data(stats).join(enter => {
    const tile = enter.append("div").attr("class", "stat");
    tile.append("strong");
    tile.append("span");
    return tile;
  });
  tiles.select("strong").text(d => number(d[1]));
  tiles.select("span").text(d => d[0]);

  const orgs = ranked(rows, orgEntries).slice(0, 10);
  const sites = ranked(rows, websiteEntries).slice(0, 10);
  const citationsWithUnknown = rows.filter(d => d.unresolved).length;
  d3.select("#source-note").text(`Answers citing each resolved host. ${number(citationsWithUnknown)} answers in this view have a citation with an unresolved destination.`);
  bars("#organizations", orgs, orgs[0]?.value, number, d => `${d.value} answers`);
  bars("#websites", sites, sites[0]?.value, number, d => `${d.value} answers`, "sources");
  const pairs = agreement(cohortRows, cohort.models).filter(pair =>
    !model || pair.label.split(" / ").includes(names[model]));
  bars("#agreement", pairs, 1, pct, d => `${pct(d.value)} average share in common`);
  bars("#contacts", contacts(rows), 1, pct, d => pct(d.value));
  verifiedRoutes(rows, model ? [model] : cohort.models);
  screenedRoutes(rows);
  groupTable(rows, filters.dimension.property("value"));
}

options(filters.cohort, Object.entries(study.cohorts).map(([key, c]) => [key, c.label]));
const geminiPrompts = new Set(study.cohorts.gemini.prompts);
const geminiModels = new Set(study.cohorts.gemini.models);
const hasGeminiReview = study.records.some(row =>
  row.route_review && geminiPrompts.has(row.prompt) && geminiModels.has(row.model));
filters.cohort.property("value", hasGeminiReview ? "gemini" : "original");
Object.values(filters).forEach(control => control.on("change", redraw));
redraw();
