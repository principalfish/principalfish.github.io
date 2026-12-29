// ─── Poll tracker (view) ──────────────────────────────────────────────────────
//
// Renders the poll-tracker SVG chart, its party/view/range controls, and the
// poll-tracker view activation. Extracted from dom.js so it ships only in the bundle of a
// page whose manifest enables the `pollTracker` feature — the page entry imports this
// module and wires its controls. DOM + d3 chart code; reads the shared `state`/`manifest`.

import * as d3 from "../site/vendor/d3.v7.esm.js";
import { state, manifest, page } from "../state.js";
import { escapeHtml, DEFAULT_PARTY_COLOUR } from "../utils.js";
import { fetchJson } from "../files.js";
import { parsePollTrackerData } from "./polltracker.js";
import {
  chanceSeries,
  drawPollTrackerBands,
  firstChanceIndex,
  pollTrackerCapabilities,
  pollTrackerTooltipValues,
  pollTrackerUncertaintyNote,
} from "./polltracker-uncertainty.js";

// Base path for data fetches (mirrors app.js): page-relative 'data' by default.
const DATA_BASE = page.dataBase || "data";

const POLLTRACKER_RANGE_ATTR = "data-polltracker-range";
const POLLTRACKER_VIEW_ATTR = "data-polltracker-view";
const POLLTRACKER_BALLOT_ATTR = "data-polltracker-ballot";
const POLLTRACKER_AXIS_CLASS = "maps-polltracker-axis";
const POLLTRACKER_AXIS_LABEL_CLASS = "maps-polltracker-axis-label";
const POLLTRACKER_PARTY_TOGGLE_CLASS = "maps-polltracker-party-toggle";
const POLLTRACKER_LINE_STROKE_WIDTH = 2.1;
const POLLTRACKER_HIT_STROKE_WIDTH = 14;
const POLLTRACKER_EMPTY_CLASS = "maps-polltracker-empty";
const POLLTRACKER_GRID_LINE_CLASS = "maps-polltracker-grid-line";

// Wrapper element that the poll tracker SVG chart and tooltip overlay are mounted into.
const pollTrackerChartWrap = document.getElementById("mapsPollTrackerChartWrap");
// Container for the per-party checkbox toggles, built once per page load.
const pollTrackerPartyControls = document.getElementById("mapsPollTrackerPartyControls");
// Checkbox, shared by Seats and Votes — when checked, the chart shades 90% bands and the tooltip
// lists the 90% range. The seat lines are the seats each party wins either way.
const pollTrackerShowUncertaintyInput = document.getElementById("mapsPollTrackerShowUncertainty");
// The one view drawn: "seats", "votes", "chances" (being the largest party) or "majority".
let chartView = "seats";
// The ballot the Votes view draws where the data has both: "constituency" or "list".
let voteBallot = "constituency";
// The series field each chance view draws; Seats and Votes are not in it.
const CHANCE_METRICS = { chances: "pLargest", majority: "pMaj" };

/**
 * Wires the Uncertainty box, the view and ballot radios, and all [data-polltracker-range] buttons so each
 * change re-renders the chart; clicking a range button also updates the active button. Guards
 * each control against double-wiring via a dataset flag.
 * @returns {void}
 */
export function wirePollTrackerControls() {
  if (pollTrackerShowUncertaintyInput && pollTrackerShowUncertaintyInput.dataset.wired !== "true") {
    pollTrackerShowUncertaintyInput.addEventListener("change", () => {
      if (state.view === "polltracker") renderPollTracker();
    });
    pollTrackerShowUncertaintyInput.dataset.wired = "true";
  }
  // The views are one radio group; the chosen radio's data attribute names the view.
  document.querySelectorAll(`[${POLLTRACKER_VIEW_ATTR}]`).forEach((radio) => {
    if (radio.dataset.wired === "true") return;
    radio.addEventListener("change", () => {
      if (!radio.checked) return;
      chartView = radio.getAttribute(POLLTRACKER_VIEW_ATTR);
      if (state.view === "polltracker") renderPollTracker();
    });
    radio.dataset.wired = "true";
  });
  document.querySelectorAll(`[${POLLTRACKER_BALLOT_ATTR}]`).forEach((radio) => {
    if (radio.dataset.wired === "true") return;
    radio.addEventListener("change", () => {
      if (!radio.checked) return;
      voteBallot = radio.getAttribute(POLLTRACKER_BALLOT_ATTR);
      if (state.view === "polltracker") renderPollTracker();
    });
    radio.dataset.wired = "true";
  });

  document.querySelectorAll(`[${POLLTRACKER_RANGE_ATTR}]`).forEach((button) => {
    if (button.dataset.wired === "true") return;
    button.addEventListener("click", () => {
      const nextRange = button.getAttribute(POLLTRACKER_RANGE_ATTR) || "all";
      document.querySelectorAll(`[${POLLTRACKER_RANGE_ATTR}]`).forEach((candidate) => {
        candidate.classList.toggle(
          "is-active",
          candidate.getAttribute(POLLTRACKER_RANGE_ATTR) === nextRange,
        );
      });
      if (state.view === "polltracker") renderPollTracker();
    });
    button.dataset.wired = "true";
  });

  // Re-render the chart on window resize so its SVG dimensions track the container. Wired
  // here (once, from the page entry) rather than in core dom.js, which stays feature-free.
  // Guarded like the button listeners above so a repeat call can't stack listeners.
  if (!resizeListenerWired) {
    window.addEventListener("resize", () => {
      if (state.view === "polltracker") renderPollTracker();
    });
    resizeListenerWired = true;
  }
}

let resizeListenerWired = false;

let partyControlsRendered = false;

/**
 * Renders the poll tracker view: party toggles (once per page load) and the chart.
 * Subsequent calls only re-render the chart, since the toggle state is preserved on the DOM.
 * @returns {void}
 */
export function renderPollTracker() {
  if (!partyControlsRendered) {
    renderPollTrackerPartyControls();
    partyControlsRendered = true;
  }
  renderPollTrackerViewControls();
  renderPollTrackerChart();
}

/**
 * Shows the controls the data and the selected view call for, and the note: Chances and Majority
 * are offered when the data has any chances, the Uncertainty box on Seats or Votes when that
 * metric has bands, and the ballot switch on Votes when the data has a list vote.
 * @returns {void}
 */
function renderPollTrackerViewControls() {
  const { chances, listVotes } = pollTrackerCapabilities(state.pollTrackerData);
  document.getElementById("mapsPollTrackerChancesOption").hidden = !chances;
  document.getElementById("mapsPollTrackerMajorityOption").hidden = !chances;
  document.getElementById("mapsPollTrackerUncertaintyToggle").hidden = !pollTrackerBandsAvailable();
  document.getElementById("mapsPollTrackerBallotSwitch").hidden = !(
    chartView === "votes" && listVotes
  );
  // Keeps the radios in step when opening a tracker resets the view.
  document.querySelectorAll(`[${POLLTRACKER_VIEW_ATTR}]`).forEach((radio) => {
    radio.checked = radio.getAttribute(POLLTRACKER_VIEW_ATTR) === chartView;
  });
  document.querySelectorAll(`[${POLLTRACKER_BALLOT_ATTR}]`).forEach((radio) => {
    radio.checked = radio.getAttribute(POLLTRACKER_BALLOT_ATTR) === voteBallot;
  });
  const note = document.getElementById("mapsPollTrackerUncertaintyNote");
  const noted = chartView in CHANCE_METRICS || pollTrackerUncertaintyShown();
  note.hidden = !noted;
  note.textContent = noted ? pollTrackerUncertaintyNote(chartView, listVotes) : "";
}

/**
 * Whether the selected view has 90% bands to show. Never on Chances or Majority, which have none.
 * @returns {boolean}
 */
function pollTrackerBandsAvailable() {
  const { seatBands, voteBands, listBands } = pollTrackerCapabilities(state.pollTrackerData);
  const drawnVoteBands = pollTrackerListShown() ? listBands : voteBands;
  return (chartView === "seats" && seatBands) || (chartView === "votes" && drawnVoteBands);
}

/**
 * Whether the Votes view draws the list ballot: it is chosen and the data has one.
 * @returns {boolean}
 */
function pollTrackerListShown() {
  return (
    chartView === "votes" &&
    voteBallot === "list" &&
    pollTrackerCapabilities(state.pollTrackerData).listVotes
  );
}

/**
 * Whether the bands and tooltip range are drawn: the Uncertainty box is ticked and the selected
 * view has bands. The box keeps its tick while hidden, so the choice returns with it.
 * @returns {boolean}
 */
function pollTrackerUncertaintyShown() {
  return Boolean(pollTrackerShowUncertaintyInput?.checked) && pollTrackerBandsAvailable();
}

/**
 * The parsed data the chart draws: plain Seats or Votes lines use the series with no segment
 * breaks; with bands shown, and on the chance views, the series is broken at each segment boundary so
 * one run's values never join another's across it.
 * @returns {{timeline: Array, seriesByParty: Map}}
 */
function pollTrackerDrawnData() {
  return chartView in CHANCE_METRICS || pollTrackerUncertaintyShown()
    ? state.pollTrackerData
    : (state.pollTrackerData.continuous ?? state.pollTrackerData);
}

/**
 * Returns the party key values of all checked party toggle checkboxes in the poll tracker controls.
 * @returns {string[]} Array of party key strings for all currently checked party toggle inputs.
 */
function polltrackerSelectedParties() {
  return Array.from(
    document.querySelectorAll(`.${POLLTRACKER_PARTY_TOGGLE_CLASS} input[type="checkbox"]`),
  )
    .filter((input) => input.checked)
    .map((input) => input.value);
}

/**
 * Renders the poll tracker D3 SVG chart into pollTrackerChartWrap.
 * Draws the selected view's metric against one left axis, one line per selected party (and the
 * dotted hung line on Chances and Majority). Respects the current date-range selection and includes a
 * crosshair tooltip on hover.
 * @returns {void}
 */
function renderPollTrackerChart() {
  // Reset the chart
  pollTrackerChartWrap.innerHTML = "";
  pollTrackerChartWrap.style.position = "relative";

  // Read inputs.
  const selectedParties = polltrackerSelectedParties();
  const chances = chartView in CHANCE_METRICS;
  const withBands = pollTrackerUncertaintyShown();
  // Chances are plotted as percentages in votePct (see chanceSeries).
  const valueKey = chartView === "seats" ? "seats" : "votePct";

  // Bail with a friendly message if there's no data, or if the user has deselected every party.
  if (!pollTrackerDrawnData().timeline.length) {
    pollTrackerChartWrap.innerHTML = `<div class="${POLLTRACKER_EMPTY_CLASS}">No poll tracker data available.</div>`;
    return;
  }
  if (!selectedParties.length && !chances) {
    pollTrackerChartWrap.innerHTML = `<div class="${POLLTRACKER_EMPTY_CLASS}">Select at least one party.</div>`;
    return;
  }

  // Slice the visible window from the back of the full timeline based on the user range selection.
  const { visibleTimeline, windowStart } = pollTrackerWindow(chances);

  // Resolve responsive SVG dimensions and reserved margins.
  const { width, height, margin, innerWidth, innerHeight } = pollTrackerDimensions();

  // Build the SVG canvas, plot group, tooltip overlay, and the crosshair line.
  const { svg, plot, tooltip, crosshairLine } = pollTrackerScaffold(
    width,
    height,
    margin,
    innerHeight,
  );

  // Compute scales, per-party windowed series, and the line generator.
  const { x, useTimeScale } = pollTrackerXScale(visibleTimeline, innerWidth);
  const ordinarySeries = pollTrackerSelectedSeries(selectedParties, windowStart);
  const selectedSeries = chances
    ? chanceSeries(
        ordinarySeries,
        CHANCE_METRICS[chartView],
        state.pollTrackerData.hung.slice(windowStart),
      )
    : ordinarySeries;
  const y = chances
    ? d3.scaleLinear().domain([0, 100]).range([innerHeight, 0])
    : pollTrackerYScale(selectedSeries, innerHeight, withBands);
  const xAt = (index) => (useTimeScale ? x(visibleTimeline[index].dateValue) : x(index));
  // `.defined(...)` skips nulls, so a line breaks (rather than connects through) before a party
  // first appears in the data and at a segment boundary.
  const line = d3
    .line()
    .defined((value) => Number.isFinite(value))
    .x((_value, index) => xAt(index))
    .y((value) => y(value));

  // Paint background grid and axes.
  pollTrackerDrawGrid(plot, { y, innerWidth });
  pollTrackerDrawXAxis(plot, { x, useTimeScale, visibleTimeline, innerHeight });
  pollTrackerDrawYAxis(plot, { y, innerWidth, innerHeight });

  // Construct tooltip handlers closed over the current render's scales and DOM refs.
  const { showTrackerTooltip, hideTrackerTooltip } = pollTrackerTooltipHandlers({
    svg,
    tooltip,
    crosshairLine,
    margin,
    innerWidth,
    width,
    height,
    useTimeScale,
    x,
    visibleTimeline,
    withBands,
  });

  // Paint the bands, lines and legend, then mount the SVG.
  if (withBands) drawPollTrackerBands(plot, selectedSeries, xAt, y, d3.area, chartView);
  pollTrackerDrawLines(plot, {
    selectedSeries,
    valueKey,
    line,
    xAt,
    y,
    showTrackerTooltip,
    hideTrackerTooltip,
  });
  if (chances) pollTrackerDrawChancesLegend(svg, { width, margin });
  pollTrackerChartWrap.appendChild(svg.node());
}

/**
 * Resolves the visible slice of the poll tracker timeline based on the user's range selection.
 * The active [data-polltracker-range] button's value is either 'all' (whole timeline) or a
 * numeric day count; Number('all') is NaN so the isFinite guard naturally falls through to the
 * full length.
 *
 * A chance view then starts no earlier than the first date with any chance, so central-only
 * history before the first simulated run (such as the election-day result) leaves no empty
 * stretch; a range window that already starts later is unaffected.
 * @param {boolean} [chances=false] - Whether a chance view is drawn.
 * @returns {{visibleTimeline: Array<{dateKey: string, dateValue: Date}>, windowStart: number}}
 */
function pollTrackerWindow(chances = false) {
  const timeline = pollTrackerDrawnData().timeline;
  const activeBtn = document.querySelector(`[${POLLTRACKER_RANGE_ATTR}].is-active`);
  const requested = Number(activeBtn?.getAttribute(POLLTRACKER_RANGE_ATTR));
  const windowSize =
    Number.isFinite(requested) && requested > 0
      ? Math.min(requested, timeline.length)
      : timeline.length;
  const firstChance = chances ? firstChanceIndex(state.pollTrackerData) : -1;
  const windowStart = Math.max(timeline.length - windowSize, firstChance);
  return { visibleTimeline: timeline.slice(windowStart), windowStart };
}

/**
 * Resolves chart dimensions: responsive width (760px floor, 8px gutter), fixed height,
 * and reserved margins for the left and bottom axes and their labels.
 * @returns {{
 *   width: number,
 *   height: number,
 *   margin: {top: number, right: number, bottom: number, left: number},
 *   innerWidth: number,
 *   innerHeight: number
 * }}
 */
function pollTrackerDimensions() {
  const width = Math.max(760, pollTrackerChartWrap.clientWidth - 8);
  const height = 520;
  const margin = { top: 14, right: 16, bottom: 58, left: 70 };
  return {
    width,
    height,
    margin,
    innerWidth: width - margin.left - margin.right,
    innerHeight: height - margin.top - margin.bottom,
  };
}

/**
 * Builds the SVG canvas, the plot group (translated by margins), an HTML tooltip overlay, and
 * a vertical crosshair line. Mounts the tooltip into pollTrackerChartWrap; the SVG is mounted by the caller.
 * @param {number} width
 * @param {number} height
 * @param {{top:number,right:number,bottom:number,left:number}} margin
 * @param {number} innerHeight
 * @returns {{svg: object, plot: object, tooltip: HTMLDivElement, crosshairLine: object}}
 */
function pollTrackerScaffold(width, height, margin, innerHeight) {
  const svg = d3.create("svg").attr("viewBox", `0 0 ${width} ${height}`);
  const plot = svg.append("g").attr("transform", `translate(${margin.left},${margin.top})`);

  const tooltip = document.createElement("div");
  tooltip.className = "maps-polltracker-tooltip";
  tooltip.hidden = true;
  pollTrackerChartWrap.appendChild(tooltip);

  const crosshairLine = plot
    .append("line")
    .attr("class", "maps-polltracker-crosshair")
    .attr("y1", 0)
    .attr("y2", innerHeight)
    .attr("opacity", 0);

  return { svg, plot, tooltip, crosshairLine };
}

/**
 * Builds the X scale. With ≥2 entries we use a real time scale so points are placed at their
 * actual dates (gaps span proportionally). The 1-entry edge case can't form a time domain, so
 * fall back to a degenerate linear scale — only one point to plot, positioning is trivial.
 * @param {Array<{dateValue: Date}>} visibleTimeline
 * @param {number} innerWidth
 * @returns {{x: object, useTimeScale: boolean}}
 */
function pollTrackerXScale(visibleTimeline, innerWidth) {
  const useTimeScale = visibleTimeline.length > 1;
  const x = useTimeScale
    ? d3
        .scaleTime()
        .domain(d3.extent(visibleTimeline.map((entry) => entry.dateValue)))
        .range([0, innerWidth])
    : d3.scaleLinear().domain([0, 0]).range([0, innerWidth]);
  return { x, useTimeScale };
}

/**
 * Reshapes the per-party series down to just the visible window. Skips parties with no data.
 * The seats/votePct arrays are sliced to align positionally with visibleTimeline. While the list
 * ballot is shown, votePct, voteLo and voteHi hold its values.
 * @param {string[]} selectedParties - party keys checked in the toggle list
 * @param {number} windowStart - index in the full timeline where the visible window begins
 * @returns {Array<{
 *   partyKey: string,
 *   partyName: string,
 *   colour: string,
 *   seats: Array<number|null>,
 *   votePct: Array<number|null>,
 *   latestSeats: number
 * }>}
 */
function pollTrackerSelectedSeries(selectedParties, windowStart) {
  const [pctKey, loKey, hiKey] = pollTrackerListShown()
    ? ["listPct", "listLo", "listHi"]
    : ["votePct", "voteLo", "voteHi"];
  return selectedParties
    .map((partyKey) => pollTrackerDrawnData().seriesByParty.get(partyKey))
    .filter(Boolean)
    .map((series) => ({
      ...series,
      seats: series.seats.slice(windowStart),
      votePct: series[pctKey].slice(windowStart),
      voteLo: (series[loKey] || []).slice(windowStart),
      voteHi: (series[hiKey] || []).slice(windowStart),
      seatLo: (series.seatLo || []).slice(windowStart),
      seatHi: (series.seatHi || []).slice(windowStart),
      pMaj: (series.pMaj || []).slice(windowStart),
      pLargest: (series.pLargest || []).slice(windowStart),
    }));
}

/**
 * Builds the Seats or Votes y scale, with 8% headroom (`* 1.08`); vote % is capped at 100.
 * `.nice()` rounds the domain to friendly tick boundaries. The bands' upper edges count towards
 * the domain only while the bands are drawn.
 * @param {Array<{seats: Array<number|null>, votePct: Array<number|null>, seatHi: Array<number|null>, voteHi: Array<number|null>}>} selectedSeries
 * @param {number} innerHeight
 * @param {boolean} withBands - Whether the 90% bands are drawn
 * @returns {object}
 */
function pollTrackerYScale(selectedSeries, innerHeight, withBands) {
  const seats = chartView === "seats";
  const [key, bandKey] = seats ? ["seats", "seatHi"] : ["votePct", "voteHi"];
  const max =
    d3.max(
      selectedSeries.flatMap((series) =>
        (withBands ? [...series[key], ...series[bandKey]] : series[key]).filter(Number.isFinite),
      ),
    ) || 1;
  return d3
    .scaleLinear()
    .domain([0, seats ? max * 1.08 : Math.min(100, max * 1.08)])
    .nice()
    .range([innerHeight, 0]);
}

/**
 * Paints the background grid: a left axis whose inward ticks extend across the full plot width
 * as horizontal grid lines (no tick labels).
 * @param {object} plot - d3 selection for the plot group
 * @param {{y: object, innerWidth: number}} args
 * @returns {void}
 */
function pollTrackerDrawGrid(plot, { y, innerWidth }) {
  const gridAxis = d3.axisLeft(y).ticks(6);
  plot
    .append("g")
    .attr("class", POLLTRACKER_AXIS_CLASS)
    .call(gridAxis.tickSize(-innerWidth).tickFormat(""))
    .selectAll("line")
    .attr("class", POLLTRACKER_GRID_LINE_CLASS);
}

/**
 * Paints the X axis with rotated date labels. Tick density caps at ~105px per tick.
 * The 1-entry fallback emits a single tick reading the only date.
 * @param {object} plot
 * @param {{x: object, useTimeScale: boolean, visibleTimeline: Array<{dateKey: string}>, innerHeight: number}} args
 * @returns {void}
 */
function pollTrackerDrawXAxis(plot, { x, useTimeScale, visibleTimeline, innerHeight }) {
  const innerWidth = x.range()[1];
  const maxTicksByWidth = Math.max(4, Math.floor(innerWidth / 105));
  const xAxisGroup = plot
    .append("g")
    .attr("class", POLLTRACKER_AXIS_CLASS)
    .attr("transform", `translate(0,${innerHeight})`)
    .call(
      useTimeScale
        ? d3
            .axisBottom(x)
            .ticks(maxTicksByWidth)
            .tickFormat((value) => d3.timeFormat("%Y-%m-%d")(value))
        : d3
            .axisBottom(x)
            .tickValues([0])
            .tickFormat(() => visibleTimeline[0]?.dateKey || ""),
    );
  xAxisGroup
    .selectAll("text")
    .style("text-anchor", "end")
    .attr("dx", "-0.38em")
    .attr("dy", "0.44em")
    .attr("transform", "rotate(-32)");
}

/**
 * Paints the left y axis with the selected view's label, and the "Date" label. Vote % and
 * probability ticks are formatted with a `%` suffix.
 * @param {object} plot
 * @param {{y: object, innerWidth: number, innerHeight: number}} args
 * @returns {void}
 */
function pollTrackerDrawYAxis(plot, { y, innerWidth, innerHeight }) {
  const axis = d3.axisLeft(y).ticks(7);
  if (chartView !== "seats") axis.tickFormat((value) => `${Number(value).toFixed(1)}%`);
  plot.append("g").attr("class", POLLTRACKER_AXIS_CLASS).call(axis);
  plot
    .append("text")
    .attr("class", POLLTRACKER_AXIS_LABEL_CLASS)
    .attr("transform", "rotate(-90)")
    .attr("x", -innerHeight / 2)
    .attr("y", -52)
    .attr("text-anchor", "middle")
    .text({ seats: "Seats", votes: "Vote %" }[chartView] ?? "Probability %");
  plot
    .append("text")
    .attr("class", POLLTRACKER_AXIS_LABEL_CLASS)
    .attr("x", innerWidth / 2)
    .attr("y", innerHeight + 48)
    .attr("text-anchor", "middle")
    .text("Date");
}

/**
 * Returns mousemove/mouseleave handlers for the poll tracker tooltip.
 * @param {{svg: object, tooltip: HTMLElement, crosshairLine: object, margin: object, innerWidth: number, width: number, height: number, useTimeScale: boolean, x: function, visibleTimeline: Array, withBands: boolean}} args
 * @returns {{showTrackerTooltip: function, hideTrackerTooltip: function}}
 */
function pollTrackerTooltipHandlers({
  svg,
  tooltip,
  crosshairLine,
  margin,
  innerWidth,
  width,
  height,
  useTimeScale,
  x,
  visibleTimeline,
  withBands,
}) {
  const showTrackerTooltip = (event, series) => {
    const [pointerX] = d3.pointer(event, svg.node());
    const plotX = pointerX - margin.left;
    if (plotX < 0 || plotX > innerWidth) {
      tooltip.hidden = true;
      return;
    }

    // Find nearest visible timeline entry to the cursor X.
    const index = useTimeScale
      ? (() => {
          const hoveredDate = x.invert(plotX);
          const bisectDate = d3.bisector((entry) => entry.dateValue.getTime()).left;
          const candidate = bisectDate(visibleTimeline, hoveredDate.getTime());
          const leftIndex = Math.max(0, candidate - 1);
          const rightIndex = Math.min(visibleTimeline.length - 1, candidate);
          const leftDistance = Math.abs(
            visibleTimeline[leftIndex].dateValue.getTime() - hoveredDate.getTime(),
          );
          const rightDistance = Math.abs(
            visibleTimeline[rightIndex].dateValue.getTime() - hoveredDate.getTime(),
          );
          return rightDistance < leftDistance ? rightIndex : leftIndex;
        })()
      : 0;
    const xPos = useTimeScale ? x(visibleTimeline[index]?.dateValue) : x(index);
    const timelinePoint = visibleTimeline[index];
    const partyColour = series.colour || DEFAULT_PARTY_COLOUR;

    crosshairLine.attr("x1", xPos).attr("x2", xPos).attr("opacity", 1).raise();

    tooltip.innerHTML = `
      <div class="maps-polltracker-tooltip-party"><span class="maps-party-swatch" style="background:${partyColour}"></span>${escapeHtml(series.partyName)}</div>
      <div>${timelinePoint?.dateKey || ""}</div>
      ${pollTrackerTooltipValues(series, index, {
        metric: chartView,
        ranges: withBands,
      })
        .map(([label, value]) => `<div>${escapeHtml(label)}: ${escapeHtml(value)}</div>`)
        .join("")}
    `;
    const tooltipX = Math.min(width - 220, Math.max(8, pointerX + 14));
    const tooltipY = Math.min(height - 96, Math.max(8, event.offsetY + 10));
    tooltip.style.left = `${tooltipX}px`;
    tooltip.style.top = `${tooltipY}px`;
    tooltip.hidden = false;
  };
  const hideTrackerTooltip = () => {
    tooltip.hidden = true;
    crosshairLine.attr("opacity", 0);
  };
  return { showTrackerTooltip, hideTrackerTooltip };
}

/**
 * Draws the per-series lines. For each series we paint TWO paths:
 *   - the visible coloured line (solid, or dotted for the hung chance)
 *   - a thicker invisible "hit area" line on top, which catches mousemove/mouseleave for the tooltip.
 * This keeps thin visible lines easy to hover without making the visible stroke fat.
 *
 * A d3 line through a single point paints nothing (no segments), so a series whose visible
 * window holds exactly one reading — a brand-new tracker with one model run, or a party that
 * only appeared on the final day — would be invisible. Those lone readings get an explicit
 * dot instead.
 * @param {object} plot
 * @param {{selectedSeries: Array, valueKey: string, line: function, xAt: function, y: function, showTrackerTooltip: function, hideTrackerTooltip: function}} args
 * @returns {void}
 */
function pollTrackerDrawLines(
  plot,
  { selectedSeries, valueKey, line, xAt, y, showTrackerTooltip, hideTrackerTooltip },
) {
  selectedSeries.forEach((series) => {
    const values = series[valueKey];
    plot
      .append("path")
      .datum(values)
      .attr("fill", "none")
      .attr("stroke", series.colour)
      .attr("stroke-width", POLLTRACKER_LINE_STROKE_WIDTH)
      .attr("stroke-dasharray", series.isHung ? "2 4" : null)
      .attr("d", line);
    plot
      .append("path")
      .datum(values)
      .attr("fill", "none")
      .attr("stroke", "transparent")
      .attr("stroke-width", POLLTRACKER_HIT_STROKE_WIDTH)
      .attr("d", line)
      .on("mousemove", (event) => showTrackerTooltip(event, series))
      .on("mouseleave", hideTrackerTooltip);
    values.forEach((value, index) => {
      if (!Number.isFinite(value)) return;
      if (Number.isFinite(values[index - 1]) || Number.isFinite(values[index + 1])) return;
      plot
        .append("circle")
        .attr("cx", xAt(index))
        .attr("cy", y(value))
        .attr("r", 4.5)
        .attr("fill", series.colour)
        .attr("stroke", series.colour)
        .attr("stroke-width", 2)
        .on("mousemove", (event) => showTrackerTooltip(event, series))
        .on("mouseleave", hideTrackerTooltip);
    });
  });
}

/**
 * Paints the top-right legend explaining a chance view's line styles.
 * @param {object} svg
 * @param {{width: number, margin: {top: number, right: number}}} args
 * @returns {void}
 */
function pollTrackerDrawChancesLegend(svg, { width, margin }) {
  const legend = svg
    .append("g")
    .attr("transform", `translate(${width - margin.right},${margin.top - 2})`);
  legend
    .append("text")
    .text(
      `Solid = ${chartView === "majority" ? "Majority" : "Largest-party"} chance, Dotted = Hung`,
    )
    .attr("fill", "#334155")
    .attr("text-anchor", "end")
    .style("font", '700 11px "DM Sans", "Segoe UI", sans-serif');
}

/**
 * Renders the party toggle checkboxes for the poll tracker.
 * Pre-selects a fixed set of the main UK parties (Reform, Labour, Conservative, Lib Dems, Green, SNP).
 * Toggling a checkbox re-renders the chart.
 * @returns {void}
 */
function renderPollTrackerPartyControls() {
  // 1. Order parties so the largest (most recent projected seats) appears first;
  //    party name is used as a stable alphabetical tiebreaker on ties.
  const partyRows = Array.from(pollTrackerDrawnData().seriesByParty.values()).sort(
    (a, b) => b.latestSeats - a.latestSeats || a.partyName.localeCompare(b.partyName),
  );

  // 2. Decide which checkboxes start checked from the manifest's default party IDs.
  //    partyKey on each series is String(partyId), so coerce IDs to strings for the lookup.
  const defaultPartyIds =
    manifest.parliamentFeatures[state.currentParliament]?.polltrackerDefaultParties ?? [];
  const defaultSelectedPartySet = new Set(defaultPartyIds.map(String));

  // 3. Rebuild the toggle list. Each row is a <label> wrapping:
  //    [ <input type=checkbox> ] [ colour swatch ] [ party name text ]
  //    The change handler triggers a chart re-render.
  pollTrackerPartyControls.innerHTML = "";
  partyRows.forEach((row) => {
    const label = document.createElement("label");
    label.className = POLLTRACKER_PARTY_TOGGLE_CLASS;

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.value = row.partyKey;
    checkbox.checked = defaultSelectedPartySet.has(row.partyKey);
    checkbox.addEventListener("change", () => renderPollTrackerChart());

    const swatch = document.createElement("span");
    swatch.className = "maps-party-swatch";
    swatch.style.background = row.colour;

    const text = document.createElement("span");
    text.textContent = row.partyName;

    label.append(checkbox, swatch, text);
    pollTrackerPartyControls.appendChild(label);
  });
}

// ─── Activation ────────────────────────────────────────────────────────────────

/**
 * Switches the app into poll tracker mode: loads the parliament's poll-tracker data, parses
 * it into the shared state, and renders the controls + chart. Invoked by the page entry via
 * the `activatePollTrackerMode` feature hook passed to `startApp`.
 * @returns {Promise<void>}
 */
let activationVersion = 0;

export async function activatePollTrackerMode() {
  const version = ++activationVersion;
  const parliament = state.currentParliament;
  document.body.classList.add("maps-polltracker-mode");
  // Reset before the fetch, so a view chosen while the data loads is kept.
  chartView = "seats";
  voteBallot = "constituency";
  if (pollTrackerShowUncertaintyInput) pollTrackerShowUncertaintyInput.checked = false;

  const dataPath = manifest.parliamentFeatures[state.currentParliament].polltrackerDataPath;
  const data = await fetchJson(`${DATA_BASE}/${dataPath}`);
  if (
    version !== activationVersion ||
    state.currentParliament !== parliament ||
    state.view !== "polltracker"
  )
    return;
  state.pollTrackerData = {
    ...parsePollTrackerData(data),
    continuous: parsePollTrackerData(data, { segmentBreaks: false }),
  };
  partyControlsRendered = false;
  renderPollTracker();
}
