const rankFields = { f1: "f1Rank", precision: "precisionRank", recall: "recallRank" };
const comparisonCohort = "MLEvolve_196_full";
const tabs = [...document.querySelectorAll('[role="tab"]')];
const sortButtons = [...document.querySelectorAll("[data-metric]")];
const evaluation = document.querySelector("#evaluation");
const rankingCommodity = document.querySelector("#ranking-commodity");
const rankingFilters = document.querySelector("#ranking-filters");
const tableRows = document.querySelector("#ranking-rows");
const panel = document.querySelector("#ranking-panel");
const count = document.querySelector("#result-count");
const rankingScroll = document.querySelector("#ranking-scroll");
const comparison = document.querySelector("#node-comparison");
const nodeResults = document.querySelector("#node-results");
const retry = document.querySelector("#retry-nodes");
const weekSelect = document.querySelector("#evaluation-week");
const matrixScroll = document.querySelector(".matrix-scroll");
const nodeHead = document.querySelector("#node-head");
const state = { commodity: "all", metric: "f1", ascending: false, rows: [] };
const nodeRequests = new Map();
const chosenWeeks = new Map();
const nodeMarks = {
  hit: ["✓", "적중"], miss: ["✕", "놓침"], extra: ["+", "추가 선택"],
  selected: ["○", "선택"], skipped: ["—", "미선택"], unavailable: ["·", "미산출"],
};
let currentMatrix;

function displayName(row) {
  if (row.entry === "all_candidate_edges") return "모든 후보 간선 선택";
  if (isModel(row)) return `MLEvolve · ${row.step == null ? row.entry : `step ${row.step}`}`;
  return row.evaluation === "S02_196_full" ? `E09 · ${row.entry}` : row.entry;
}

function isModel(row) {
  return row.evaluation === comparisonCohort && row.entry !== "all_candidate_edges";
}

function element(tag, value, className) {
  const node = document.createElement(tag);
  node.textContent = value;
  if (className) node.className = className;
  return node;
}

function renderTable() {
  const { metric, ascending } = state;
  const commodity = rankingCommodity.value;
  const rankField = rankFields[metric];
  const ranked = state.rows.filter((row) => row.commodity === commodity
    && (evaluation.value === "all" || evaluation.value === row.evaluation))
    .sort((left, right) => (ascending ? -1 : 1) * (left[rankField] - right[rankField]));
  tableRows.replaceChildren(...ranked.map((row) => {
    const tr = element("tr", "", isModel(row) ? "model" : "");
    const name = element("th", displayName(row), "experiment-name");
    name.scope = "row";
    tr.append(element("td", row[rankField]), name);
    for (const key of Object.keys(rankFields)) {
      const value = row[key].toFixed(5);
      const rank = row[rankFields[key]];
      const cell = element("td", "", key === metric ? "active-metric" : "");
      if (rank === 1) {
        cell.append(element("strong", value));
      } else if (rank === 2) {
        cell.append(element("span", value, "runner-up"));
      } else {
        cell.textContent = value;
      }
      tr.append(cell);
    }
    return tr;
  }));
  for (const button of sortButtons) {
    const selected = button.dataset.metric === metric;
    const header = button.closest("th");
    header.removeAttribute("aria-sort");
    if (selected) header.setAttribute("aria-sort", ascending ? "ascending" : "descending");
    button.querySelector("span").textContent = selected ? (ascending ? "↑" : "↓") : "";
  }
  count.textContent = `${ranked.length}개 결과 · 전체 실험 순위`;
}

function renderMatrixHeader(data) {
  const entries = element("tr", "");
  for (const [label, className] of [["후보 노드", "node-name"], ["정답", "node-truth"]]) {
    const heading = element("th", label, className);
    heading.scope = "col";
    entries.append(heading);
  }
  const rows = new Map(state.rows.filter((row) => row.commodity === data.commodity)
    .map((row) => [row.entry, row]));
  for (const entry of data.entries) {
    const cell = element("th", displayName(rows.get(entry)));
    cell.scope = "col";
    entries.append(cell);
  }
  nodeHead.replaceChildren(entries);
}

function renderWeek(nodes, { date, truth, selected }) {
  const body = element("tbody", "");
  body.id = `week-${date}`;
  const answers = new Set(truth);
  const predictions = selected.map((nodes) => nodes === null ? null : new Set(nodes));
  const scored = answers.size > 0;
  const section = element("tr", "", "week-heading");
  const title = element("th", `${date} · ${scored ? `정답 ${answers.size}개` : "정답 노드 미매핑"}`, "week-date");
  title.scope = "rowgroup";
  title.colSpan = 2;
  const divider = element("td", "");
  divider.colSpan = predictions.length;
  section.append(title, divider);
  body.append(section);
  for (const [node, name] of nodes.entries()) {
    const row = element("tr", "");
    const heading = element("th", name, "node-name");
    heading.scope = "row";
    const answer = answers.has(node);
    row.append(heading, element("td", answer ? "정답" : "—", answer ? "node-truth hit" : "node-truth"));
    for (const prediction of predictions) {
      let status = "unavailable";
      if (prediction !== null) {
        if (prediction.has(node)) {
          status = scored ? (answer ? "hit" : "extra") : "selected";
        } else {
          status = answer ? "miss" : "skipped";
        }
      }
      const [symbol, label] = nodeMarks[status];
      const cell = element("td", symbol, status);
      cell.setAttribute("aria-label", label);
      cell.title = label;
      row.append(cell);
    }
    body.append(row);
  }
  return body;
}

function jumpToWeek() {
  const date = weekSelect.value;
  const week = document.getElementById(`week-${date}`);
  if (!week) return;
  chosenWeeks.set(currentMatrix, date);
  matrixScroll.scrollTop += week.getBoundingClientRect().top - nodeHead.getBoundingClientRect().bottom;
}

async function showMatrix(commodity) {
  nodeResults.hidden = true;
  retry.hidden = true;
  count.textContent = "상세 데이터를 불러오는 중";
  if (!nodeRequests.has(commodity)) {
    nodeRequests.set(commodity, fetch(`./data/nodes/${commodity}.json?v=20261202-10`, { cache: "no-cache" })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
      }).catch((error) => {
        nodeRequests.delete(commodity);
        throw error;
      }));
  }
  try {
    const data = await nodeRequests.get(commodity);
    if (state.commodity !== commodity) return;
    if (currentMatrix !== commodity) {
      renderMatrixHeader(data);
      const weeks = [...data.weeks].reverse();
      const table = nodeHead.parentElement;
      const bodies = document.createDocumentFragment();
      for (const week of weeks) bodies.append(renderWeek(data.nodes, week));
      for (const body of [...table.tBodies]) body.remove();
      table.append(bodies);
      weekSelect.replaceChildren(...weeks.map(({ date }) => element("option", date)));
      currentMatrix = commodity;
    }
    nodeResults.hidden = false;
    weekSelect.value = chosenWeeks.get(commodity) ?? data.weeks.at(-1).date;
    matrixScroll.scrollLeft = 0;
    jumpToWeek();
    count.textContent = `${data.weeks.length}주 · ${data.entries.length}개 실험`;
  } catch (error) {
    if (state.commodity !== commodity) return;
    nodeRequests.delete(commodity);
    retry.hidden = false;
    count.textContent = "상세 데이터를 불러오지 못했습니다.";
    console.error(error);
  }
}

function renderView() {
  const { commodity, rows } = state;
  const matrix = commodity !== "all";
  rankingScroll.hidden = matrix || !rows.length;
  comparison.hidden = !matrix || !rows.length;
  rankingFilters.hidden = matrix;
  if (!rows.length) return;
  if (matrix) showMatrix(commodity);
  else renderTable();
}

function activateTab(tab, focus) {
  state.commodity = tab.dataset.commodity;
  for (const item of tabs) {
    item.setAttribute("aria-selected", String(item === tab));
    item.tabIndex = item === tab ? 0 : -1;
  }
  panel.setAttribute("aria-labelledby", tab.id);
  if (focus) tab.focus();
  renderView();
}

for (const [index, tab] of tabs.entries()) {
  tab.addEventListener("click", () => activateTab(tab, false));
  tab.addEventListener("keydown", (event) => {
    const targets = { ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length, Home: 0, End: tabs.length - 1 };
    if (!Object.hasOwn(targets, event.key)) return;
    event.preventDefault();
    activateTab(tabs[targets[event.key]], true);
  });
}
evaluation.addEventListener("change", renderTable);
rankingCommodity.addEventListener("change", renderTable);
retry.addEventListener("click", () => showMatrix(state.commodity));
weekSelect.addEventListener("change", jumpToWeek);
document.querySelector("#jump-week").addEventListener("click", jumpToWeek);
for (const button of sortButtons) {
  button.addEventListener("click", () => {
    const { metric } = button.dataset;
    state.ascending = metric === state.metric && !state.ascending;
    state.metric = metric;
    renderTable();
  });
}

async function initialize() {
  try {
    const response = await fetch("./data/leaderboard.json?v=20261202-10", { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const { rows } = await response.json();
    state.rows = rows;
    evaluation.disabled = false;
    rankingCommodity.disabled = false;
    renderView();
  } catch (error) {
    count.textContent = "데이터를 불러오지 못했습니다. 페이지를 새로고침해 주세요.";
    console.error(error);
  }
}
initialize();
