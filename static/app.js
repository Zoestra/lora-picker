"use strict";

/* ================================================================== setup */
const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
const VARIANT_CLASS_COUNT = 6;
const THEMES = new Set(["dark", "light", "daemon"]);
const DEFAULT_THEME = "dark";
const FILTERS = new Set(["all", "undecided", "keep", "candidate", "fix", "blooper", "reject"]);
const DECISIONS = new Set(["keep", "candidate", "fix", "blooper", "reject"]);
const DECISION_LABELS = {
  keep: "ACCEPT",
  candidate: "CANDIDATE",
  fix: "FIX",
  blooper: "BLOOPER",
  reject: "REJECT",
};
const DECISION_KEYS = { a: "keep", b: "blooper", r: "reject", f: "fix", c: "candidate", x: null };
const FILTER_LABELS = {
  all: "ALL",
  undecided: "UNDECIDED",
  keep: "ACCEPTED",
  candidate: "CANDIDATE",
  fix: "FIX",
  blooper: "BLOOPER",
  reject: "REJECTED",
};
const STORAGE = {
  character: "loraPicker.character",
  filter: "loraPicker.filter",
  showRejected: "loraPicker.showRejected",
  hiddenVariants: "loraPicker.hiddenVariants",
  density: "loraPicker.density",
  weights: "loraPicker.weights",
  refWidth: "loraPicker.refWidth",
  meBrushSizes: "loraPicker.maskBrushSizes",
  theme: "loraPicker.theme",
};
const MIN_LEAF = 150;
const RAIL_WIDTH = 36;
const REF_MIN_WIDTH = 260;
const REF_DEFAULT_WIDTH = 380;
const UNDO_LIMIT = 200;
const INITIAL_FILTER = FILTERS.has(localStorage.getItem(STORAGE.filter))
  ? localStorage.getItem(STORAGE.filter) : "all";
const INITIAL_SHOW_REJECTED = localStorage.getItem(STORAGE.showRejected) === "1"
  || INITIAL_FILTER === "reject";

// Browser-native title tooltips can stay on screen when the window loses
// focus. Temporarily lift the title attributes on blur and restore them on
// focus; this dismisses the tooltip without losing the hint text.
const heldTooltipTitles = new Map();
function dismissNativeTooltips() {
  for (const element of document.querySelectorAll("[title]")) {
    if (!heldTooltipTitles.has(element)) {
      heldTooltipTitles.set(element, element.getAttribute("title"));
    }
    element.removeAttribute("title");
  }
}
function restoreNativeTooltips() {
  for (const [element, title] of heldTooltipTitles) {
    if (!element.hasAttribute("title")) element.setAttribute("title", title);
  }
  heldTooltipTitles.clear();
}

const els = {
  grid: $("#grid"),
  character: $("#character-select"),
  theme: $("#theme-select"),
  subtitle: $("#subtitle"),
  statKept: $("#stat-kept"),
  statCandidate: $("#stat-candidate"),
  statFix: $("#stat-fix"),
  statBloopers: $("#stat-bloopers"),
  statUndecided: $("#stat-undecided"),
  statRejected: $("#stat-rejected"),
  statTotal: $("#stat-total"),
  progress: $("#progress-kept"),
  density: $("#density"),
  refresh: $("#refresh"),
  export: $("#export"),
  help: $("#help"),
  helpDialog: $("#help-dialog"),
  helpClose: $("#help-close"),
  helpConfig: $("#help-config"),
  helpSources: $("#help-sources"),
  helpUnmatched: $("#help-unmatched"),
  helpDataDir: $("#help-data-dir"),
  helpConfigPath: $("#help-config-path"),
  helpReset: $("#help-reset-layout"),
  warning: $("#warning-banner"),
  warningToggle: $("#warning-toggle"),
  warningSummary: $("#warning-summary"),
  warningBody: $("#warning-body"),
  scanState: $("#scan-state"),
  footerVersion: $("#footer-version"),
  footerConfig: $("#footer-config"),
  variantTabs: $("#variant-tabs"),
  variantTabList: $("#variant-tab-list"),
  variantReset: $("#variant-reset"),
  showRejected: $("#show-rejected"),
  showRejectedCount: $("#show-rejected-count"),
  filterCounts: {
    all: $("#filter-all-count"),
    undecided: $("#filter-undecided-count"),
    keep: $("#filter-keep-count"),
    candidate: $("#filter-candidate-count"),
    fix: $("#filter-fix-count"),
    blooper: $("#filter-blooper-count"),
    reject: $("#filter-reject-count"),
  },
  lightbox: $("#lightbox"),
  lbStage: $("#lb-stage"),
  lbViewport: $("#lb-viewport"),
  lbRefTab: $("#lb-ref-tab"),
  lbRefPanel: $("#lb-ref-panel"),
  lbRefGrip: $("#lb-ref-grip"),
  lbRefClose: $("#lb-ref-close"),
  lbRefThumbs: $("#lb-ref-thumbs"),
  lbRefImage: $("#lb-ref-image"),
  lbRefEmpty: $("#lb-ref-empty"),
  lbRefLabel: $("#lb-ref-label"),
  lbRefCount: $("#lb-ref-count"),
  lbRefMode: $("#lb-ref-mode"),
  lbRefAcceptedCount: $("#lb-ref-accepted-count"),
  lbRefAcceptedThumbs: $("#lb-ref-accepted-thumbs"),
  lbRefAcceptedPrev: $("#lb-ref-accepted-prev"),
  lbRefAcceptedNext: $("#lb-ref-accepted-next"),
  lbRefAcceptedLabel: $("#lb-ref-accepted-label"),
  lbRefAccepted: $(".ref-accepted"),
  refHostMain: $("#ref-host-main"),
  refHostMask: $("#ref-host-mask"),
  meMain: $("#me-main"),
  lbImage: $("#lb-image"),
  lbLoading: $("#lb-loading"),
  lbPose: $("#lb-pose"),
  lbVariant: $("#lb-variant"),
  lbVersion: $("#lb-version"),
  lbCounter: $("#lb-counter"),
  lbZoom: $("#lb-zoom"),
  lbPath: $("#lb-path"),
  lbStatus: $("#lb-status"),
  lbKeep: $("#lb-keep"),
  lbCandidate: $("#lb-candidate"),
  lbFix: $("#lb-fix"),
  lbBlooper: $("#lb-blooper"),
  lbReject: $("#lb-reject"),
  lbClear: $("#lb-clear"),
  lbPrev: $("#lb-prev"),
  lbNext: $("#lb-next"),
  lbClose: $("#lb-close"),
  lbFit: $("#lb-fit"),
  lbZoomIn: $("#lb-zoom-in"),
  lbZoomOut: $("#lb-zoom-out"),
  lbCopy: $("#lb-copy"),
  lbMask: $("#lb-mask"),
  contextMenu: $("#context-menu"),
  toasts: $("#toast-region"),
  maskOpen: $("#mask-editor-open"),
  maskEditor: $("#mask-editor"),
  mePose: $("#me-pose"),
  meVariant: $("#me-variant"),
  meVersion: $("#me-version"),
  meCounter: $("#me-counter"),
  mePrev: $("#me-prev"),
  meNext: $("#me-next"),
  meSave: $("#me-save"),
  meClose: $("#me-close"),
  meFlags: $("#me-flags"),
  meEraser: $("#me-eraser"),
  meBrush: $("#me-brush"),
  meBrushSize: $("#me-brush-size"),
  meUndo: $("#me-undo"),
  meRedo: $("#me-redo"),
  meFit: $("#me-fit"),
  meStatus: $("#me-status"),
  meViewport: $("#me-viewport"),
  meEmpty: $("#me-empty"),
  meStage: $("#me-stage"),
  meImage: $("#me-image"),
  meMaskLayers: $("#me-mask-layers"),
  meBrushCursor: $("#me-brush-cursor"),
  mePath: $("#me-path"),
};

const state = {
  data: null,
  attempts: new Map(),
  decisionUndo: new Map(),
  character: localStorage.getItem(STORAGE.character) || null,
  theme: loadTheme(),
  filter: INITIAL_FILTER,
  showRejected: INITIAL_SHOW_REJECTED,
  density: clamp(Number(localStorage.getItem(STORAGE.density)) || 210, 160, 320),
  weights: loadWeights(),
  hiddenVariants: loadHiddenVariants(),
  solo: null,
  collapsed: new Set(),
  minimized: new Set(),
  minimizeRestore: new Map(),
  preSoloWeights: null,
  preSoloCollapsed: null,
  preCollapseWeights: null,
  hoveredId: null,
  dragId: null,
  suppressClickUntil: 0,
  pendingReveal: null,
  refPanelOpen: false,
  refIndex: 0,
  refId: null,
  refPreviewAcceptedId: null,
  refWidth: Number(localStorage.getItem(STORAGE.refWidth)) || null,
  refManual: false,
  refResize: null,
  refCardId: null,
  references: [],
  fetching: false,
  refreshing: false,
  rendered: false,
  lastLoaded: 0,
  poll: null,
  warningOpen: false,
  splitDrag: null,
  railDrag: null,
  contextId: null,
  contextOrigin: null,
  lb: {
    id: null,
    nav: [],
    index: 0,
    scale: 1,
    fitScale: 1,
    x: 0,
    y: 0,
    drag: null,
    didPan: false,
    loadToken: 0,
    openedFrom: null,
  },
  me: {
    open: false,
    list: [],
    index: 0,
    id: null,
    attempt: null,
    pose: null,
    variant: null,
    width: 0,
    height: 0,
    workW: 0,
    workH: 0,
    workScale: 1,
    flags: [],
    activeFlag: null,
    eraser: false,
    brush: 24,
    brushSizes: loadMeBrushSizes(),
    strokes: [],
    redo: [],
    stroke: null,
    pan: null,
    x: 0,
    y: 0,
    scale: 1,
    fitScale: 1,
    spaceDown: false,
    loadToken: 0,
    loaded: false,
    dirty: false,
    editVersion: 0,
    saveTimer: null,
    canvases: new Map(),
    lastPoint: null,
  },
};

let channel = null;
try {
  channel = new BroadcastChannel("lora-picker");
  channel.onmessage = (event) => {
    const message = event.data;
    if (!message) return;
    if (message.type === "decision") {
      applyDecisionLocal(message.id, message.decision, false);
    }
  };
} catch (_) {
  channel = null;
}

/* ================================================================ helpers */
function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function loadHiddenVariants() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE.hiddenVariants) || "[]");
    if (!Array.isArray(parsed)) return new Set();
    return new Set(parsed.filter((value) => typeof value === "string"));
  } catch (_) {
    return new Set();
  }
}

function saveHiddenVariants() {
  try {
    localStorage.setItem(STORAGE.hiddenVariants, JSON.stringify([...state.hiddenVariants]));
  } catch (_) { /* ignore */ }
}

function loadWeights() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE.weights) || "");
    if (Array.isArray(parsed) && parsed.length >= 2 && parsed.every((n) => Number.isFinite(n) && n > 0)) {
      return parsed;
    }
  } catch (_) { /* ignore */ }
  return [1, 1, 1];
}

function saveWeights() {
  try { localStorage.setItem(STORAGE.weights, JSON.stringify(state.weights)); } catch (_) { /* ignore */ }
}

function loadTheme() {
  try {
    const stored = localStorage.getItem(STORAGE.theme);
    return THEMES.has(stored) ? stored : DEFAULT_THEME;
  } catch (_) {
    return DEFAULT_THEME;
  }
}

function applyTheme(value, { remember = true } = {}) {
  const theme = THEMES.has(value) ? value : DEFAULT_THEME;
  state.theme = theme;
  document.documentElement.dataset.theme = theme;
  if (els.theme) els.theme.value = theme;
  if (!remember) return;
  try { localStorage.setItem(STORAGE.theme, theme); } catch (_) { /* ignore */ }
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[ch]);
}

function escapeAttr(value) {
  return escapeHtml(value).replace(/`/g, "&#96;");
}

function escapeSelector(value) {
  if (window.CSS && CSS.escape) return CSS.escape(value);
  return String(value).replace(/["\\]/g, "\\$&");
}

function shortDate(seconds) {
  const date = new Date(seconds * 1000);
  if (Number.isNaN(date.getTime())) return "";
  const now = new Date();
  const options = { month: "short", day: "numeric" };
  if (date.getFullYear() !== now.getFullYear()) options.year = "2-digit";
  return date.toLocaleDateString(undefined, options);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function variantLetter(index) {
  return index < 26 ? String.fromCharCode(65 + index) : `#${index + 1}`;
}

function shortenPath(path, max = 96) {
  const text = String(path || "");
  if (text.length <= max) return text;
  return `…${text.slice(-(max - 1))}`;
}

function toast(message, kind = "") {
  const node = document.createElement("div");
  node.className = "toast";
  if (kind) node.classList.add(`is-${kind}`);
  node.textContent = message;
  els.toasts.append(node);
  while (els.toasts.children.length > 4) els.toasts.firstElementChild.remove();
  setTimeout(() => node.remove(), 3200);
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Path copied", "keep");
  } catch (_) {
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.append(area);
    area.select();
    try {
      document.execCommand("copy");
      toast("Path copied", "keep");
    } catch (err) {
      toast("Could not copy path", "error");
    } finally {
      area.remove();
    }
  }
}

/* =================================================================== data */
let csrfTokenPromise = null;

async function getCsrfToken() {
  if (!csrfTokenPromise) {
    csrfTokenPromise = fetch("/api/health", { cache: "no-store" })
      .then(async (response) => {
        if (!response.ok) throw new Error(`health request failed: HTTP ${response.status}`);
        const data = await response.json();
        if (!data.csrf_token) throw new Error("picker did not provide a CSRF token");
        return data.csrf_token;
      })
      .catch((error) => {
        csrfTokenPromise = null;
        throw error;
      });
  }
  return csrfTokenPromise;
}

async function postJson(url, payload) {
  const token = await getCsrfToken();
  return fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Picker-Token": token,
    },
    body: JSON.stringify(payload ?? {}),
  });
}

async function fetchLibrary(character = state.character) {
  const suffix = character ? `?character=${encodeURIComponent(character)}` : "";
  const response = await fetch(`/api/library${suffix}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`library request failed: HTTP ${response.status}`);
  return response.json();
}

async function loadLibrary({ quiet = false, initial = false, preserveScroll = false } = {}) {
  if (state.fetching) return;
  state.fetching = true;
  try {
    const data = await fetchLibrary();
    const previous = state.data;
    if (!previous || previous.selected !== data.selected) resetCollapseState();
    const changed = !previous
      || previous.rev !== data.rev
      || previous.selected !== data.selected
      || initial;
    const preserve = preserveScroll || (Boolean(previous)
      && previous.selected === data.selected && previous.rev === data.rev);
    state.data = data;
    state.character = data.selected || null;
    if (state.character) {
      try { localStorage.setItem(STORAGE.character, state.character); } catch (_) { /* ignore */ }
    }
    state.lastLoaded = Date.now();
    if (changed) {
      render({ preserveScroll: preserve && !initial });
    } else {
      updateChrome();
      updateWarnings();
    }
    if (data.scanning) schedulePoll();
    else updateChrome();
    openFromHash();
  } catch (error) {
    if (state.data && quiet) {
      toast(`Refresh failed: ${error.message}`, "error");
    } else {
      state.data = null;
      renderError(error.message);
    }
  } finally {
    state.fetching = false;
  }
}

function schedulePoll() {
  clearTimeout(state.poll);
  if (!state.data || !state.data.scanning) return;
  state.poll = setTimeout(async () => {
    await loadLibrary({ quiet: true });
    if (state.data && state.data.scanning) schedulePoll();
    else updateChrome();
  }, 850);
}

async function refreshLibrary() {
  if (state.refreshing) return;
  state.refreshing = true;
  els.refresh.disabled = true;
  els.refresh.classList.add("is-busy");
  try {
    const response = await postJson("/api/refresh", {});
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    toast("Rescanning source folders…");
    for (let attempt = 0; attempt < 80; attempt += 1) {
      await sleep(500);
      if (!state.fetching) await loadLibrary({ quiet: true });
      if (!state.data || !state.data.scanning) break;
    }
    if (state.data) {
      updateChrome();
      toast(`${state.data.totals.images} images matched`, "keep");
    }
  } catch (error) {
    toast(`Rescan failed: ${error.message}`, "error");
  } finally {
    state.refreshing = false;
    els.refresh.disabled = false;
    els.refresh.classList.remove("is-busy");
    updateChrome();
  }
}

/* ================================================================= render */
function render({ preserveScroll = false } = {}) {
  const data = state.data;
  const scrolls = preserveScroll ? captureScrolls() : null;
  els.grid.replaceChildren();
  state.attempts = new Map();
  if (!data) {
    renderError("No response from the picker server.");
    return;
  }

  updateChrome();
  updateWarnings();
  pruneCollapseState();

  if (!data.poses.length) {
    els.variantTabs.hidden = true;
    els.grid.append(buildEmptyState());
    state.rendered = true;
    return;
  }

  renderVariantTabs();
  renderReferencePanel();
  const fragment = document.createDocumentFragment();
  const template = document.createElement("template");
  for (const pose of data.poses) {
    template.innerHTML = buildPoseRow(pose);
    if (template.content.firstElementChild) fragment.append(template.content.firstElementChild);
  }
  els.grid.append(fragment);
  decorateMaskChips();

  applyVariantVisibility();
  applyCollapse();
  applyWeights();
  applyDensity(false);
  applyFilter();

  state.rendered = true;
  requestAnimationFrame(() => {
    $$(".filmstrip", els.grid).forEach((strip) => {
      if (scrolls) {
        const key = stripKey(strip);
        if (scrolls.has(key)) strip.scrollLeft = scrolls.get(key);
      } else {
        // Cards are grouped accepted → unsorted → rejected, so start at the
        // accepted end instead of jumping to the rejected tail.
        strip.scrollLeft = 0;
      }
      updateScrollButtons(strip);
    });
    if (state.pendingReveal) {
      const revealId = state.pendingReveal;
      state.pendingReveal = null;
      const card = $(`.attempt[data-id="${escapeSelector(revealId)}"]`, els.grid);
      if (card && !card.hidden) {
        card.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
        card.classList.add("is-flash");
        setTimeout(() => card.classList.remove("is-flash"), 1600);
      }
    }
    if (state.lb.id && state.attempts.has(state.lb.id)) {
      rebuildLightboxNav();
    } else if (state.lb.id) {
      closeLightbox();
    }
    openFromHash();
  });
}

function buildPoseRow(pose) {
  const variants = pose.variants || [];
  const leaves = variants.map((variant, index) => buildLeaf(pose, variant, index)).join("");
  const poseId = String(pose.id ?? pose.key ?? "");
  const index = /^\d+$/.test(poseId) ? poseId.padStart(2, "0") : poseId;
  const keep = Number(pose.kept) || 0;
  const candidate = Number(pose.candidates) || 0;
  const fix = Number(pose.fixes) || 0;
  const bloopers = Number(pose.bloopers) || 0;
  const reject = Number(pose.rejected) || 0;
  const undecided = Number(pose.undecided) || 0;
  const total = Number(pose.total) || 0;
  const skeletonAlt = `${pose.label} skeleton`;

  return (
    `<section class="pose-row" data-pose-key="${escapeAttr(pose.key)}">`
    + `<aside class="pose-rail">`
    + `<div class="pose-head"><span class="pose-index">${escapeHtml(index)}</span>`
    + `<span class="pose-total" data-role="pose-total">${total} SHOT${total === 1 ? "" : "S"}</span></div>`
    + `<div class="pose-label">${escapeHtml(pose.label)}</div>`
    + `<div class="pose-figure"><img src="${escapeAttr(pose.skeleton)}" alt="${escapeAttr(skeletonAlt)}" loading="lazy" decoding="async"></div>`
    + `<div class="pose-counts"><span class="keep-count" data-role="pose-kept">${keep} A</span>`
    + `<span class="candidate-count" data-role="pose-candidate">${candidate} C</span>`
    + `<span class="fix-count" data-role="pose-fix">${fix} F</span>`
    + `<span class="blooper-count" data-role="pose-bloopers">${bloopers} B</span>`
    + `<span class="reject-count" data-role="pose-rejected">${reject} R</span>`
    + `<span data-role="pose-undecided">${undecided} ?</span></div>`
    + `</aside>`
    + leaves
    + `</section>`
  );
}

function buildLeaf(pose, variant, index) {
  const letter = variantLetter(index);
  const attempts = variant.attempts || [];
  const body = attempts.length
    ? attempts.map((attempt, attemptIndex) => buildAttempt(pose, variant, attempt, attemptIndex, attempts.length)).join("")
    : `<div class="leaf-empty"><b>◇</b><span>NO ATTEMPTS</span><small>awaiting generations</small></div>`;
  const note = `<div class="filter-note" hidden>NO MATCHING SHOTS</div>`;
  const total = Number(variant.total) || 0;
  const kept = Number(variant.kept) || 0;

  return (
    `<article class="leaf variant-${index % VARIANT_CLASS_COUNT}" data-variant-key="${escapeAttr(variant.key)}" data-variant-id="${escapeAttr(variant.id)}">`
    + `<button type="button" class="leaf-rail${index === 0 ? " is-edge" : ""}" data-leaf-bar="${escapeAttr(variant.key)}"`
    + (index === 0
      ? ` title="Double-click to minimize / restore ${escapeAttr(variant.label)}"`
      : ` title="Drag to move this boundary · double-click to minimize / restore ${escapeAttr(variant.label)}"`)
    + ` aria-expanded="true">`
    + `<span class="leaf-rail-glyph">◆</span>`
    + `<span class="leaf-rail-letter">${escapeHtml(letter)}</span>`
    + `<span class="leaf-rail-name">${escapeHtml(variant.label)}</span>`
    + `<span class="leaf-rail-state">−</span>`
    + `</button>`
    + `<div class="leaf-body">`
    + `<header class="leaf-tab" title="${escapeAttr(variant.label)}">`
    + `<span class="leaf-glyph">◆</span>`
    + `<span class="leaf-title"><b>${escapeHtml(letter)}</b><span>${escapeHtml(variant.label)}</span></span>`
    + `<span class="leaf-meta" data-role="leaf-count"><span class="kept">${kept}</span>/${total}</span>`
    + `<span class="leaf-tools">`
    + `<button type="button" data-scroll="-1" title="Scroll older" aria-label="Scroll older">‹</button>`
    + `<button type="button" data-scroll="1" title="Scroll newer" aria-label="Scroll newer">›</button>`
    + `<button type="button" data-latest title="Jump to newest" aria-label="Jump to newest">⇥</button>`
    + `</span></header>`
    + `<div class="filmstrip" tabindex="0" aria-label="${escapeAttr(`${pose.label} ${variant.label} attempts`)}">${body}${note}</div>`
    + `</div>`
    + `</article>`
  );
}

function fixFlagDefs() {
  return state.data?.fix_flags || [];
}

function fixFlagDef(flagId) {
  return fixFlagDefs().find((def) => def.id === flagId) || null;
}

function fixFlagKeyMap() {
  const map = new Map();
  for (const def of fixFlagDefs()) {
    for (const key of [def.key, ...(def.aliases || [])]) {
      const normalized = String(key || "").toLowerCase();
      if (normalized && !map.has(normalized)) map.set(normalized, def);
    }
  }
  return map;
}

function maskChipsHtml(attempt) {
  return (attempt.mask_categories || []).map((flagId) => {
    const def = fixFlagDef(flagId);
    const text = def ? def.label : flagId;
    return `<span class="mask-chip" data-mask-chip="${escapeAttr(flagId)}"`
      + ` title="Mask layer: ${escapeAttr(text)}">${escapeHtml(text)}</span>`;
  }).join("");
}

function decorateMaskChips(root = els.grid) {
  $$(".mask-chip", root).forEach((chip) => {
    const def = fixFlagDef(chip.dataset.maskChip);
    if (def) chip.style.setProperty("--chip-color", def.color || "#ffa024");
  });
}

function buildAttempt(pose, variant, attempt, index, total) {
  const decision = normalizeDecision(attempt.decision) || "none";
  const badge = DECISION_LABELS[decision] || "";
  const undecided = attemptIsUndecided(attempt);
  const isLatest = attempt.latest !== undefined ? Boolean(attempt.latest) : index === total - 1;
  const label = `${pose.label} ${variant.label} ${attempt.version_label}`
    + (decision === "none" ? "" : `, ${decision}`);
  const loading = isLatest ? "eager" : "lazy";
  state.attempts.set(attempt.id, { attempt, pose, variant });

  return (
    `<figure class="attempt" data-id="${escapeAttr(attempt.id)}" data-decision="${decision}"`
    + ` data-undecided="${undecided ? "true" : "false"}"`
    + ` data-reassigned="${attempt.reassigned ? "true" : "false"}" draggable="true"`
    + ` tabindex="0" role="button" aria-label="${escapeAttr(label)}"`
    + ` title="${escapeAttr(`${attempt.name} — click to inspect, drag to another leaf`)}">`
    + `<div class="thumb-frame">`
    + `<img class="thumb" src="${escapeAttr(attempt.thumb)}" alt="${escapeAttr(label)}"`
    + ` loading="${loading}" decoding="async" draggable="false">`
    + `<span class="decision-badge">${badge}</span>`
    + `<span class="mask-chips">${maskChipsHtml(attempt)}</span>`
    + (isLatest ? `<span class="latest-badge">LATEST</span>` : "")
    + `<span class="attempt-index">${String(index + 1).padStart(2, "0")}</span>`
    + `<span class="hover-keys">A ACC · C CAND · F FIX · B BLOOP · R REJ</span>`
    + `</div>`
    + `<figcaption><span class="ver">${escapeHtml(attempt.version_label)}</span>`
    + (attempt.reassigned ? `<span class="moved-mark" title="Moved from its original category">↔</span>` : "")
    + `<span class="mask-mark" title="Repair mask saved"${attempt.masked ? "" : " hidden"}>▧</span>`
    + `<span class="shot-time" title="${escapeAttr(attempt.mtime_iso || "")}">${escapeHtml(shortDate(attempt.mtime))}</span></figcaption>`
    + `</figure>`
  );
}

function buildEmptyState() {
  const wrapper = document.createElement("div");
  wrapper.className = "empty-state";
  const data = state.data;
  const sources = (data?.sources || []).map((source) => (
    `<li><span class="${source.exists ? "keep-text" : "reject-text"}">${source.exists ? "FOUND" : "MISSING"}</span> `
    + `<span class="mono">${escapeHtml(source.root || "(no root)")}</span>`
    + ` — ${Number(source.matched) || 0} matched</li>`
  )).join("");
  wrapper.innerHTML = (
    `<div class="eyebrow">NO POSES // CONFIG REQUIRED</div>`
    + `<h2>Point the picker at your generations.</h2>`
    + `<p>There are no pose definitions and no matched images yet. Add poses and source folders to `
    + `<code>${escapeHtml(data?.config_path || "config.json")}</code>, or create `
    + `<code>manifest.json</code> with explicit image entries.</p>`
    + (sources ? `<ul>${sources}</ul>` : "")
    + `<p class="dim">This app never moves or edits images. Accept/reject decisions live in a local SQLite database.</p>`
    + `<div class="empty-state-actions"><button type="button" class="btn" data-action="refresh">RESCAN SOURCES</button>`
    + `<button type="button" class="btn" data-action="help">SETUP / SHORTCUTS</button></div>`
  );
  return wrapper;
}

function renderError(message) {
  els.variantTabs.hidden = true;
  els.grid.replaceChildren();
  const wrapper = document.createElement("div");
  wrapper.className = "empty-state";
  wrapper.innerHTML = (
    `<div class="eyebrow">CONNECTION LOST</div>`
    + `<h2>The picker server did not answer.</h2>`
    + `<p>${escapeHtml(message || "Unknown error")}</p>`
    + `<p>Start the picker again, then retry.</p>`
    + `<div class="empty-state-actions"><button type="button" class="btn" data-action="retry">RETRY</button></div>`
  );
  els.grid.append(wrapper);
  els.scanState.textContent = "OFFLINE";
  els.scanState.className = "scan-state is-error";
  state.rendered = false;
}

/* ================================================================ chrome */
function updateChrome() {
  const data = state.data;
  if (!data) return;
  const character = (data.characters || []).find((item) => item.id === data.selected);
  const poseCount = (data.poses || []).length;
  const totals = data.totals || { images: 0, kept: 0, rejected: 0, bloopers: 0, undecided: 0 };

  els.subtitle.textContent = data.selected
    ? `${character?.label || data.selected} · ${poseCount} pose${poseCount === 1 ? "" : "s"} · ${totals.images} shots`
    : "no character selected";

  if (document.activeElement !== els.character) {
    const current = data.selected || "";
    const options = (data.characters || []).map((item) => (
      `<option value="${escapeAttr(item.id)}">${escapeHtml(item.label)} · ${Number(item.count) || 0}</option>`
    ));
    if (current && !(data.characters || []).some((item) => item.id === current)) {
      options.push(`<option value="${escapeAttr(current)}">${escapeHtml(current)}</option>`);
    }
    els.character.innerHTML = options.join("") || `<option value="">no characters</option>`;
    els.character.value = current;
    els.character.disabled = !options.length;
  }

  els.statKept.textContent = String(totals.kept);
  els.statCandidate.textContent = String(totals.candidates || 0);
  els.statFix.textContent = String(totals.fixes || 0);
  els.statBloopers.textContent = String(totals.bloopers);
  els.statUndecided.textContent = String(totals.undecided);
  els.statRejected.textContent = String(totals.rejected);
  els.statTotal.textContent = String(totals.images);
  els.progress.style.width = totals.images ? `${(totals.kept / totals.images) * 100}%` : "0%";

  updateFilterCounts();

  if (data.scanning) {
    els.scanState.textContent = "SCANNING SOURCES…";
    els.scanState.className = "scan-state is-live";
  } else if (data.prefetching) {
    els.scanState.textContent = "BUILDING THUMBNAILS…";
    els.scanState.className = "scan-state is-live";
  } else {
    els.scanState.textContent = `LIVE · REV ${data.rev ?? 0}`;
    els.scanState.className = "scan-state";
  }

  els.footerVersion.textContent = `v${data.version || "0.1.0"}`;
  els.footerConfig.textContent = data.config_path || "";
  els.footerConfig.title = data.config_path || "";
  document.title = character?.label
    ? `LoRA Picker // ${character.label}`
    : "LoRA Picker";
}

function updateWarnings() {
  const data = state.data;
  if (!data) return;
  const warnings = [];
  const seen = new Set();
  const add = (text) => {
    if (text && !seen.has(text)) { seen.add(text); warnings.push(text); }
  };
  (data.warnings || []).forEach(add);
  if (data.last_scan_error) add(`Last scan failed: ${data.last_scan_error}`);
  if ((data.unmatched_count || 0) > 0) {
    add(`${data.unmatched_count} image(s) did not match the configured pattern.`);
  }
  if (data.totals && data.totals.images === 0 && (data.poses || []).length) {
    add("No images matched yet. Check the source roots and filename pattern.");
  }
  if (!warnings.length) {
    els.warning.hidden = true;
    return;
  }
  els.warning.hidden = false;
  els.warningSummary.textContent = `${warnings.length} scanner warning${warnings.length === 1 ? "" : "s"}`;
  const unmatched = (data.unmatched || []).map((item) => (
    `<li><code>${escapeHtml(item.file)}</code> — ${escapeHtml(item.reason)} <span class="dim">(${escapeHtml(item.root)})</span></li>`
  )).join("");
  els.warningBody.innerHTML = (
    `<ul>${warnings.map((text) => `<li>${escapeHtml(text)}</li>`).join("")}</ul>`
    + (unmatched ? `<p class="dim">Unmatched samples:</p><ul>${unmatched}</ul>` : "")
  );
  els.warningBody.hidden = !state.warningOpen;
  els.warningToggle.setAttribute("aria-expanded", String(state.warningOpen));
}

function updateCountsUI() {
  const data = state.data;
  if (!data) return;
  const count = (list, decision) => list.filter((item) => normalizeDecision(item.decision) === decision).length;
  for (const pose of data.poses) {
    for (const variant of pose.variants) {
      const attempts = variant.attempts || [];
      variant.total = attempts.length;
      variant.kept = count(attempts, "keep");
      variant.candidates = count(attempts, "candidate");
      variant.fixes = count(attempts, "fix");
      variant.bloopers = count(attempts, "blooper");
      variant.rejected = count(attempts, "reject");
      variant.undecided = attempts.filter(attemptIsUndecided).length;
    }
    pose.total = pose.variants.reduce((sum, variant) => sum + variant.total, 0);
    pose.kept = pose.variants.reduce((sum, variant) => sum + variant.kept, 0);
    pose.candidates = pose.variants.reduce((sum, variant) => sum + variant.candidates, 0);
    pose.fixes = pose.variants.reduce((sum, variant) => sum + variant.fixes, 0);
    pose.bloopers = pose.variants.reduce((sum, variant) => sum + variant.bloopers, 0);
    pose.rejected = pose.variants.reduce((sum, variant) => sum + variant.rejected, 0);
    pose.undecided = pose.variants.reduce((sum, variant) => sum + variant.undecided, 0);
  }
  const allAttempts = data.poses.flatMap((pose) => (
    pose.variants.flatMap((variant) => variant.attempts || [])
  ));
  data.totals = {
    images: data.poses.reduce((sum, pose) => sum + pose.total, 0),
    kept: data.poses.reduce((sum, pose) => sum + pose.kept, 0),
    candidates: data.poses.reduce((sum, pose) => sum + pose.candidates, 0),
    fixes: data.poses.reduce((sum, pose) => sum + pose.fixes, 0),
    bloopers: data.poses.reduce((sum, pose) => sum + pose.bloopers, 0),
    rejected: data.poses.reduce((sum, pose) => sum + pose.rejected, 0),
    undecided: allAttempts.filter(attemptIsUndecided).length,
  };

  for (const char of data.characters || []) {
    if (char.id !== data.selected) continue;
    char.count = allAttempts.length;
    char.kept = count(allAttempts, "keep");
    char.candidates = count(allAttempts, "candidate");
    char.fixes = count(allAttempts, "fix");
    char.bloopers = count(allAttempts, "blooper");
    char.rejected = count(allAttempts, "reject");
  }

  els.statKept.textContent = String(data.totals.kept);
  els.statCandidate.textContent = String(data.totals.candidates);
  els.statFix.textContent = String(data.totals.fixes);
  els.statBloopers.textContent = String(data.totals.bloopers);
  els.statUndecided.textContent = String(data.totals.undecided);
  els.statRejected.textContent = String(data.totals.rejected);
  els.statTotal.textContent = String(data.totals.images);
  els.progress.style.width = data.totals.images
    ? `${(data.totals.kept / data.totals.images) * 100}%` : "0%";
  updateFilterCounts();

  $$(".pose-row", els.grid).forEach((row) => {
    const pose = data.poses.find((item) => item.key === row.dataset.poseKey);
    if (!pose) return;
    const total = $('[data-role="pose-total"]', row);
    const kept = $('[data-role="pose-kept"]', row);
    const candidate = $('[data-role="pose-candidate"]', row);
    const fix = $('[data-role="pose-fix"]', row);
    const bloopers = $('[data-role="pose-bloopers"]', row);
    const rejected = $('[data-role="pose-rejected"]', row);
    const undecided = $('[data-role="pose-undecided"]', row);
    if (total) total.textContent = `${pose.total} SHOT${pose.total === 1 ? "" : "S"}`;
    if (kept) kept.textContent = `${pose.kept} A`;
    if (candidate) candidate.textContent = `${pose.candidates} C`;
    if (fix) fix.textContent = `${pose.fixes} F`;
    if (bloopers) bloopers.textContent = `${pose.bloopers} B`;
    if (rejected) rejected.textContent = `${pose.rejected} R`;
    if (undecided) undecided.textContent = `${pose.undecided} ?`;
    $$(".leaf", row).forEach((leaf) => {
      const variant = pose.variants.find((item) => item.key === leaf.dataset.variantKey);
      const countNode = $('[data-role="leaf-count"]', leaf);
      if (variant && countNode) countNode.innerHTML = `<span class="kept">${variant.kept}</span>/${variant.total}`;
    });
  });
  updateVariantTabCounts();
  applyFilter();
}

/* =============================================================== layout */
function variantSummaries() {
  const data = state.data;
  if (!data) return [];
  const map = new Map();
  const result = [];
  const poseCount = (data.poses || []).length;
  const add = (variant) => {
    let entry = map.get(variant.key);
    if (!entry) {
      entry = {
        key: variant.key,
        id: variant.id,
        label: variant.label,
        total: 0,
        kept: 0,
        poses: 0,
        acceptedPoses: 0,
        complete: false,
      };
      map.set(variant.key, entry);
      result.push(entry);
    }
    entry.total += Number(variant.total) || 0;
    entry.kept += Number(variant.kept) || 0;
    entry.poses += 1;
    if (Number(variant.kept) > 0) entry.acceptedPoses += 1;
  };
  for (const pose of data.poses) {
    for (const variant of pose.variants) add(variant);
  }
  if (!result.length) {
    for (const variant of data.selected_variants || []) add(variant);
  }
  for (const entry of result) {
    entry.complete = poseCount > 0
      && entry.poses === poseCount
      && entry.acceptedPoses === poseCount;
  }
  return result;
}

function renderVariantTabs() {
  const variants = variantSummaries();
  if (!variants.length) {
    els.variantTabs.hidden = true;
    els.variantTabList.replaceChildren();
    return;
  }
  els.variantTabs.hidden = false;
  els.variantTabList.innerHTML = variants.map((variant, index) => {
    const letter = variantLetter(index);
    const count = `${variant.kept}A/${variant.total}`;
    const complete = variant.complete ? " is-complete" : "";
    return `<button type="button" class="variant-tab variant-${index % VARIANT_CLASS_COUNT}${complete}"`
      + ` data-variant-tab="${escapeAttr(variant.key)}"`
      + ` title="${variant.complete ? "Every pose has an accepted shot — " : ""}Click to show/hide ${escapeAttr(variant.label)}"`
      + ` aria-pressed="${state.hiddenVariants.has(variant.key) ? "false" : "true"}">`
      + `<b>${escapeHtml(letter)}</b><span>${escapeHtml(variant.label)}</span>`
      + `<span class="vt-count">${count}</span></button>`;
  }).join("");
  updateVariantTabsState();
}

function updateVariantTabCounts() {
  const variants = variantSummaries();
  const byKey = new Map(variants.map((variant) => [variant.key, variant]));
  $$(".variant-tab", els.variantTabList).forEach((button) => {
    const variant = byKey.get(button.dataset.variantTab);
    const count = $(".vt-count", button);
    if (variant && count) count.textContent = `${variant.kept}A/${variant.total}`;
    button.classList.toggle("is-complete", Boolean(variant?.complete));
    if (variant) {
      button.title = `${variant.complete ? "Every pose has an accepted shot — " : ""}`
        + `Click to show/hide ${variant.label}`;
    }
  });
}

function updateVariantTabsState() {
  $$(".variant-tab", els.variantTabList).forEach((button) => {
    const key = button.dataset.variantTab;
    const hidden = state.hiddenVariants.has(key);
    button.classList.toggle("is-off", hidden);
    button.classList.toggle("is-minimized", state.minimized.has(key));
    button.setAttribute("aria-pressed", hidden ? "false" : "true");
  });
}

function applyVariantVisibility() {
  $$(".pose-row", els.grid).forEach((row) => {
    $$(".leaf", row).forEach((leaf) => {
      const hidden = state.hiddenVariants.has(leaf.dataset.variantKey);
      leaf.classList.toggle("is-hidden", hidden);
    });
  });
  updateVariantTabsState();
  applyWeights();
  updateAllScrollButtons();
}

function applyCollapse() {
  const solo = state.solo;
  $$(".pose-row", els.grid).forEach((row) => {
    const leaves = $$(".leaf", row);
    const hasSolo = Boolean(solo) && leaves.some((leaf) => leaf.dataset.variantKey === solo);
    row.classList.toggle("is-solo", hasSolo);
    leaves.forEach((leaf) => {
      const key = leaf.dataset.variantKey;
      const minimized = state.minimized.has(key);
      leaf.classList.toggle("is-collapsed", !hasSolo && state.collapsed.has(key));
      leaf.classList.toggle("is-solo", Boolean(hasSolo && key === solo));
      leaf.classList.toggle("is-minimized", minimized);
      const rail = $(".leaf-rail", leaf);
      const stateGlyph = $(".leaf-rail-state", leaf);
      if (rail) rail.setAttribute("aria-expanded", String(!minimized));
      if (stateGlyph) stateGlyph.textContent = minimized ? "+" : "−";
    });
  });
  updateVariantTabsState();
}

function pruneCollapseState() {
  const keys = new Set();
  for (const pose of state.data?.poses || []) {
    for (const variant of pose.variants) keys.add(variant.key);
  }
  if (state.solo && !keys.has(state.solo)) state.solo = null;
  for (const key of [...state.collapsed]) {
    if (!keys.has(key)) state.collapsed.delete(key);
  }
  for (const key of [...state.minimized]) {
    if (!keys.has(key)) state.minimized.delete(key);
  }
  for (const key of [...state.hiddenVariants]) {
    if (!keys.has(key)) state.hiddenVariants.delete(key);
  }
}

function resetCollapseState() {
  state.solo = null;
  state.collapsed.clear();
  state.minimized.clear();
  state.minimizeRestore.clear();
  state.preSoloWeights = null;
  state.preSoloCollapsed = null;
  state.weights = state.preCollapseWeights
    ? state.preCollapseWeights.slice()
    : state.weights.map((weight) => (weight > 0 ? weight : 1));
  state.preCollapseWeights = null;
  saveWeights();
}

function toggleVariantVisibility(key) {
  if (!key) return;
  if (state.hiddenVariants.has(key)) state.hiddenVariants.delete(key);
  else state.hiddenVariants.add(key);
  saveHiddenVariants();
  applyVariantVisibility();
}

function toggleSolo(key) {
  if (!key) return;
  const keys = variantSummaries().map((variant) => variant.key);
  if (!keys.includes(key)) return;
  if (state.solo === key) {
    state.solo = null;
    if (state.preSoloWeights) state.weights = state.preSoloWeights.slice();
    if (state.preSoloCollapsed) state.collapsed = new Set(state.preSoloCollapsed);
    state.preSoloWeights = null;
    state.preSoloCollapsed = null;
  } else {
    if (!state.solo) {
      state.preSoloWeights = state.weights.slice();
      state.preSoloCollapsed = new Set(state.collapsed);
    }
    state.solo = key;
    state.minimized.delete(key);
    state.collapsed = new Set(keys.filter((variantKey) => variantKey !== key));
  }
  applyCollapse();
  applyWeights();
  updateAllScrollButtons();
}

function toggleMinimized(key) {
  if (!key) return;
  if (state.solo) {
    state.solo = null;
    if (state.preSoloWeights) state.weights = state.preSoloWeights.slice();
    if (state.preSoloCollapsed) state.collapsed = new Set(state.preSoloCollapsed);
    state.preSoloWeights = null;
    state.preSoloCollapsed = null;
  }
  const row = $(".pose-row", els.grid);
  const leaves = row ? $$(".leaf", row) : [];
  const index = leaves.findIndex((leaf) => leaf.dataset.variantKey === key);
  if (state.minimized.has(key)) {
    state.minimized.delete(key);
    const restore = state.minimizeRestore.get(key);
    if (index >= 0 && restore !== undefined) {
      state.weights[index] = restore;
      state.minimizeRestore.delete(key);
      saveWeights();
    }
  } else {
    if (index >= 0) state.minimizeRestore.set(key, leaves[index].getBoundingClientRect().width);
    state.minimized.add(key);
  }
  applyCollapse();
  applyWeights();
  updateAllScrollButtons();
}

function applyWeights() {
  const solo = state.solo;
  $$(".pose-row", els.grid).forEach((row) => {
    const leaves = $$(".leaf", row);
    leaves.forEach((leaf, index) => {
      if (leaf.classList.contains("is-hidden")) return;
      if (leaf.classList.contains("is-collapsed")) return;
      if (leaf.classList.contains("is-minimized")) {
        leaf.style.flex = `0 0 ${RAIL_WIDTH}px`;
        return;
      }
      if (solo && leaf.dataset.variantKey === solo) {
        leaf.style.flex = "1 1 auto";
        return;
      }
      const weight = state.weights[index] ?? 1;
      leaf.style.flex = `${Math.max(0.05, weight)} 1 0`;
    });
  });
  while (state.weights.length < 3) state.weights.push(1);
}

function applyDensity(remember = true) {
  const value = clamp(Number(els.density.value) || state.density, 160, 320);
  state.density = value;
  document.documentElement.style.setProperty("--card-w", `${value}px`);
  els.density.value = String(value);
  if (remember) {
    try { localStorage.setItem(STORAGE.density, String(value)); } catch (_) { /* ignore */ }
  }
}

function resetLayout() {
  state.solo = null;
  state.collapsed.clear();
  state.minimized.clear();
  state.minimizeRestore.clear();
  const firstRow = $(".pose-row", els.grid);
  const count = firstRow ? $$(".leaf", firstRow).length : Math.max(3, state.weights.length);
  state.weights = Array.from({ length: count }, () => 1);
  state.preCollapseWeights = null;
  state.preSoloWeights = null;
  state.preSoloCollapsed = null;
  saveWeights();
  applyCollapse();
  applyWeights();
  updateAllScrollButtons();
  toast("Leaf widths reset");
}

function stripKey(strip) {
  const leaf = strip.closest(".leaf");
  const row = strip.closest(".pose-row");
  return `${row?.dataset.poseKey || ""}/${leaf?.dataset.variantKey || ""}`;
}

function captureScrolls() {
  const result = new Map();
  $$(".filmstrip", els.grid).forEach((strip) => result.set(stripKey(strip), strip.scrollLeft));
  return result;
}

function updateScrollButtons(strip) {
  const leaf = strip.closest(".leaf");
  if (!leaf) return;
  const max = strip.scrollWidth - strip.clientWidth;
  const atStart = strip.scrollLeft <= 2;
  const atEnd = strip.scrollLeft >= max - 2;
  const older = $('[data-scroll="-1"]', leaf);
  const newer = $('[data-scroll="1"]', leaf);
  const latest = $("[data-latest]", leaf);
  if (older) older.disabled = atStart;
  if (newer) newer.disabled = atEnd;
  if (latest) latest.disabled = !strip.querySelector(".attempt");
}

function normalizeDecision(value) {
  return DECISIONS.has(value) ? value : null;
}

// Undecided means no decision yet. Marking a shot Fix removes it from the
// Undecided filter immediately; masks are painted later in a separate step.
function attemptIsUndecided(attempt) {
  if (!attempt) return false;
  return !normalizeDecision(attempt.decision);
}

function decisionRank(decision) {
  if (decision === "keep") return 0;
  if (decision === "candidate") return 1;
  if (decision === "fix") return 2;
  if (decision === "blooper") return 3;
  if (decision === "reject") return 5;
  return 4;
}

function attemptVersionTuple(attempt) {
  if (attempt.version_num !== null && attempt.version_num !== undefined) {
    return [0, attempt.version_num, attempt.mtime, attempt.name];
  }
  return [1, attempt.mtime, attempt.name];
}

function compareAttempts(a, b) {
  const rank = decisionRank(a.decision) - decisionRank(b.decision);
  if (rank !== 0) return rank;
  const left = attemptVersionTuple(a);
  const right = attemptVersionTuple(b);
  for (let index = 0; index < Math.max(left.length, right.length); index += 1) {
    if (left[index] === right[index]) continue;
    return left[index] < right[index] ? -1 : 1;
  }
  return 0;
}

function sortAttempts() {
  if (!state.data) return;
  for (const pose of state.data.poses) {
    for (const variant of pose.variants) {
      variant.attempts.sort(compareAttempts);
      const row = $(`.pose-row[data-pose-key="${escapeSelector(pose.key)}"]`, els.grid);
      const leaf = row?.querySelector(`.leaf[data-variant-key="${escapeSelector(variant.key)}"]`);
      const strip = leaf ? $(".filmstrip", leaf) : null;
      if (!strip) continue;
      const note = $(".filter-note", strip);
      const cards = new Map($$(".attempt", strip).map((card) => [card.dataset.id, card]));
      const scroll = strip.scrollLeft;
      for (const attempt of variant.attempts) {
        const card = cards.get(attempt.id);
        if (!card) continue;
        if (note) strip.insertBefore(card, note);
        else strip.append(card);
      }
      strip.scrollLeft = scroll;
    }
  }
  if (state.lb.id) rebuildLightboxNav();
}

/* ================================================================ filter */
function updateShowRejectedUI() {
  const rejected = Number(state.data?.totals?.rejected) || 0;
  els.showRejected.classList.toggle("is-active", state.showRejected);
  els.showRejected.setAttribute("aria-pressed", String(state.showRejected));
  els.showRejectedCount.textContent = String(rejected);
  els.showRejected.title = state.showRejected
    ? "Hide rejected cards in the All view"
    : "Show rejected cards in the All view";
}

function updateFilterCounts() {
  const totals = state.data?.totals;
  if (!totals) return;
  const all = state.showRejected ? totals.images : totals.images - totals.rejected;
  els.filterCounts.all.textContent = String(all);
  els.filterCounts.undecided.textContent = String(totals.undecided);
  els.filterCounts.keep.textContent = String(totals.kept);
  els.filterCounts.candidate.textContent = String(totals.candidates || 0);
  els.filterCounts.fix.textContent = String(totals.fixes || 0);
  els.filterCounts.blooper.textContent = String(totals.bloopers);
  els.filterCounts.reject.textContent = String(totals.rejected);
  updateShowRejectedUI();
}

function applyFilter() {
  const filter = state.filter;
  $$(".filter").forEach((button) => {
    button.classList.toggle("is-active", button.dataset.filter === filter);
  });
  $$(".stat[data-stat-filter]").forEach((button) => {
    const active = button.dataset.statFilter === filter;
    button.classList.toggle("is-active", active);
    button.setAttribute("aria-pressed", String(active));
  });
  $$(".filmstrip", els.grid).forEach((strip) => {
    let visible = 0;
    $$(".attempt", strip).forEach((card) => {
      const decision = card.dataset.decision === "none" ? null : card.dataset.decision;
      const show = filter === "all"
        ? (state.showRejected || decision !== "reject")
        : (filter === "undecided" ? card.dataset.undecided === "true" : decision === filter);
      card.hidden = !show;
      if (show) visible += 1;
    });
    const note = $(".filter-note", strip);
    if (note) {
      const hasAttempts = $$(".attempt", strip).length > 0;
      const hasHiddenRejected = filter === "all" && !state.showRejected
        && $$(".attempt", strip).some((card) => card.dataset.decision === "reject");
      if (hasHiddenRejected) {
        note.hidden = visible > 0;
        note.textContent = "REJECTED HIDDEN";
      } else {
        note.hidden = !hasAttempts || visible > 0 || filter === "all";
        note.textContent = `NO ${FILTER_LABELS[filter] || filter.toUpperCase()} SHOTS`;
      }
    }
    updateScrollButtons(strip);
  });
  updateFilterCounts();
}

/* ============================================================ decisions */
function findAttempt(id) {
  return state.attempts.get(id) || null;
}

function applyDecisionLocal(id, decision, broadcast = true) {
  const hit = findAttempt(id);
  if (!hit) return;
  const normalized = normalizeDecision(decision);
  if (hit.attempt.decision === normalized) return;
  hit.attempt.decision = normalized;
  $$(`.attempt[data-id="${escapeSelector(id)}"]`, els.grid).forEach((card) => {
    card.dataset.decision = normalized || "none";
    card.dataset.undecided = attemptIsUndecided(hit.attempt) ? "true" : "false";
    const badge = $(".decision-badge", card);
    if (badge) badge.textContent = normalized ? DECISION_LABELS[normalized] : "";
  });
  sortAttempts();
  updateCountsUI();
  if (state.lb.id === id) updateLightboxDecision();
  if (state.refPanelOpen) renderAcceptedStrip();
  if (broadcast && channel) {
    channel.postMessage({ type: "decision", id, decision: normalized });
  }
}

function nextUndecidedId(afterId) {
  const nav = state.lb.nav || [];
  const index = nav.findIndex((item) => item.attempt.id === afterId);
  if (index < 0) return null;
  for (let cursor = index + 1; cursor < nav.length; cursor += 1) {
    if (attemptIsUndecided(nav[cursor].attempt)) return nav[cursor].attempt.id;
  }
  return null;
}

// Decision saves are serialized per image so rapid tags and an immediate undo
// reach the server in the order the user made them.
const decisionSaveChains = new Map();

function queueDecisionSave(id, decision) {
  const previous = decisionSaveChains.get(id) || Promise.resolve();
  const run = previous.catch(() => {}).then(async () => {
    const response = await postJson("/api/decision", { id, decision });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try { message = (await response.json()).error || message; } catch (_) { /* ignore */ }
      throw new Error(message);
    }
    return response.json();
  });
  decisionSaveChains.set(id, run);
  const cleanup = () => {
    if (decisionSaveChains.get(id) === run) decisionSaveChains.delete(id);
  };
  run.then(cleanup, cleanup);
  return run;
}

function pushDecisionUndo(character, entry) {
  if (!character) return;
  let stack = state.decisionUndo.get(character);
  if (!stack) {
    stack = [];
    state.decisionUndo.set(character, stack);
  }
  stack.push(entry);
  if (stack.length > UNDO_LIMIT) stack.splice(0, stack.length - UNDO_LIMIT);
}

function removeDecisionUndo(character, entry) {
  const stack = state.decisionUndo.get(character);
  if (!stack) return;
  const index = stack.lastIndexOf(entry);
  if (index >= 0) stack.splice(index, 1);
}

function undoLastDecision() {
  const character = state.data?.selected || state.character;
  if (!character) return false;
  const stack = state.decisionUndo.get(character);
  if (!stack || !stack.length) return false;
  let entry = null;
  while (stack.length) {
    const candidate = stack.pop();
    if (findAttempt(candidate.id)) {
      entry = candidate;
      break;
    }
  }
  if (!entry) return false;
  setDecision(entry.id, entry.from, { recordUndo: false, fromHistory: true });
  if (els.lightbox.open && state.lb.id !== entry.id) openLightbox(entry.id);
  return true;
}

function onDecisionUndoKeydown(event) {
  if (event.defaultPrevented || event.repeat) return;
  if (!(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey) return;
  if (event.key.toLowerCase() !== "z") return;
  if (els.maskEditor.open || els.helpDialog.open || !els.contextMenu.hidden) return;
  const target = event.target;
  if (target instanceof Element && target.closest(
    "input:not([type='range']):not([type='button']):not([type='checkbox']), select, textarea, [contenteditable='true']"
  )) return;
  if (undoLastDecision()) event.preventDefault();
}

async function setDecision(id, decision, { recordUndo = true, fromHistory = false } = {}) {
  const hit = findAttempt(id);
  if (!hit) return;
  const character = hit.attempt.character;
  const previous = normalizeDecision(hit.attempt.decision);
  const normalized = normalizeDecision(decision);
  // Triage flow: accepting or rejecting an undecided shot while it is open in
  // the large view advances to the next undecided shot in this pose row.
  const advance = !fromHistory && !previous
    && (normalized === "keep" || normalized === "reject")
    && els.lightbox.open
    && state.lb.id === id;
  const nextId = advance ? nextUndecidedId(id) : null;
  let undoEntry = null;
  if (recordUndo && previous !== normalized) {
    undoEntry = { id, from: previous, to: normalized };
    pushDecisionUndo(character, undoEntry);
  }
  applyDecisionLocal(id, normalized, false);
  if (advance) {
    if (nextId && state.attempts.has(nextId)) openLightbox(nextId);
    else toast("No more undecided shots in this row");
  }
  const save = queueDecisionSave(id, normalized).then((result) => {
    if (result.decision !== normalized) applyDecisionLocal(id, result.decision, false);
    if (channel) channel.postMessage({ type: "decision", id, decision: result.decision });
    return result;
  }).catch((error) => {
    const current = findAttempt(id);
    if (current && normalizeDecision(current.attempt.decision) === normalized) {
      applyDecisionLocal(id, previous, false);
    }
    if (undoEntry) removeDecisionUndo(character, undoEntry);
    toast(`Could not save decision: ${error.message}`, "error");
  });
  await save;
}

async function moveAttemptTo(id, poseKey, variantKey) {
  const hit = findAttempt(id);
  if (!hit) return;
  if (hit.pose.key === poseKey && hit.variant.key === variantKey) return;
  const targetPose = state.data?.poses.find((pose) => pose.key === poseKey);
  const targetVariant = targetPose?.variants.find((variant) => variant.key === variantKey);
  const targetLabel = `${targetPose?.label || poseKey} · ${targetVariant?.label || variantKey}`;
  try {
    const response = await postJson("/api/move", { id, pose: poseKey, variant: variantKey });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try { message = (await response.json()).error || message; } catch (_) { /* ignore */ }
      throw new Error(message);
    }
    state.pendingReveal = id;
    await loadLibrary({ quiet: true, preserveScroll: true });
    toast(`Moved to ${targetLabel}`, "keep");
  } catch (error) {
    toast(`Could not move shot: ${error.message}`, "error");
  }
}

async function resetCategoryPlacement(id) {
  const hit = findAttempt(id);
  if (!hit) return;
  try {
    const response = await postJson("/api/move", { id, clear: true });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try { message = (await response.json()).error || message; } catch (_) { /* ignore */ }
      throw new Error(message);
    }
    state.pendingReveal = id;
    await loadLibrary({ quiet: true, preserveScroll: true });
    toast("Returned to original category", "keep");
  } catch (error) {
    toast(`Could not reset category: ${error.message}`, "error");
  }
}

/* ============================================================ context menu */
function openContextMenu(id, x, y, origin = null) {
  const hit = findAttempt(id);
  if (!hit) return;
  closeContextMenu(false);
  state.contextId = id;
  state.contextOrigin = origin;
  // A modal <dialog> makes everything outside it inert. Move the menu into the
  // lightbox while it is open so right-click actions remain clickable.
  const menuParent = els.lightbox.open ? els.lightbox : document.body;
  if (els.contextMenu.parentElement !== menuParent) menuParent.append(els.contextMenu);
  const clearButton = $('[data-action="clear"]', els.contextMenu);
  if (clearButton) clearButton.disabled = !hit.attempt.decision;
  const resetButton = $('[data-action="reset-category"]', els.contextMenu);
  if (resetButton) resetButton.disabled = !hit.attempt.reassigned;
  els.contextMenu.hidden = false;
  els.contextMenu.style.left = "0px";
  els.contextMenu.style.top = "0px";
  const rect = els.contextMenu.getBoundingClientRect();
  const left = clamp(x, 6, window.innerWidth - rect.width - 6);
  const top = clamp(y, 6, window.innerHeight - rect.height - 6);
  els.contextMenu.style.left = `${left}px`;
  els.contextMenu.style.top = `${top}px`;
  const first = $("button:not(:disabled)", els.contextMenu);
  first?.focus({ preventScroll: true });
}

function closeContextMenu(restoreFocus = true) {
  if (els.contextMenu.hidden) return;
  els.contextMenu.hidden = true;
  if (els.contextMenu.parentElement !== document.body) document.body.append(els.contextMenu);
  const origin = state.contextOrigin;
  state.contextId = null;
  state.contextOrigin = null;
  if (restoreFocus && origin && document.contains(origin)) {
    origin.focus({ preventScroll: true });
  }
}

function runContextAction(action) {
  const id = state.contextId;
  if (!id) return;
  const hit = findAttempt(id);
  if (!hit) return;
  closeContextMenu(false);
  if (action === "keep") setDecision(id, "keep");
  else if (action === "candidate") setDecision(id, "candidate");
  else if (action === "fix") setDecision(id, "fix");
  else if (action === "blooper") setDecision(id, "blooper");
  else if (action === "reject") setDecision(id, "reject");
  else if (action === "clear") setDecision(id, null);
  else if (action === "open") openLightbox(id);
  else if (action === "mask") {
    if (els.lightbox.open) {
      closeLightbox();
      setTimeout(() => openMaskEditor(id), 40);
    } else {
      openMaskEditor(id);
    }
  }
  else if (action === "copy") copyText(hit.attempt.path);
  else if (action === "reset-category") resetCategoryPlacement(id);
}

/* =============================================================== lightbox */
function openLightbox(id, { updateHash = true } = {}) {
  const hit = findAttempt(id);
  if (!hit) return;
  closeContextMenu(false);
  const nav = [];
  for (const variant of hit.pose.variants || []) {
    for (const attempt of variant.attempts || []) {
      nav.push({ attempt, pose: hit.pose, variant });
    }
  }
  const index = nav.findIndex((item) => item.attempt.id === id);
  if (index < 0) return;
  state.lb.nav = nav;
  state.lb.index = index;
  state.lb.id = id;
  state.refCardId = id;
  renderReferencePanel();
  if (!els.lightbox.open) {
    state.lb.openedFrom = document.activeElement;
    els.lightbox.showModal();
    document.body.classList.add("lightbox-open");
  }
  updateReferenceHost();
  if (state.refWidth) applyReferenceWidth(state.refWidth, { persist: false });
  showLightboxIndex(index);
  if (updateHash) syncHash(id);
}

function showLightboxIndex(index) {
  const item = state.lb.nav[index];
  if (!item) return;
  state.lb.index = index;
  state.lb.id = item.attempt.id;
  state.refCardId = item.attempt.id;
  els.lbPose.textContent = `POSE ${item.pose.id ?? item.pose.key}`;
  els.lbVariant.textContent = `${variantLetter(item.pose.variants.indexOf(item.variant))} · ${item.variant.label}`;
  els.lbVersion.textContent = item.attempt.version_label;
  els.lbCounter.textContent = `${index + 1} / ${state.lb.nav.length}`;
  els.lbPath.textContent = item.attempt.path;
  els.lbPath.title = item.attempt.path;
  els.lbPrev.disabled = index <= 0;
  els.lbNext.disabled = index >= state.lb.nav.length - 1;
  updateLightboxDecision();
  // Keep a bound master following the variant as you browse, unless you have
  // pinned a master yourself or are previewing an accepted shot.
  if (state.refPanelOpen && !state.refManual && !state.refPreviewAcceptedId) {
    const preferred = preferredReferenceIndex(item.variant.key);
    if (preferred >= 0 && preferred !== state.refIndex) setReference(preferred, { manual: false });
  }

  const token = ++state.lb.loadToken;
  const source = item.attempt.full;
  if (els.lbImage.dataset.source === source && els.lbImage.classList.contains("is-ready")) {
    fitView();
    return;
  }
  els.lbImage.dataset.source = source;
  els.lbImage.classList.remove("is-ready");
  els.lbLoading.hidden = false;
  els.lbImage.alt = `${item.pose.label} ${item.variant.label} ${item.attempt.version_label}`;
  els.lbImage.src = source;
  if (els.lbImage.complete && els.lbImage.naturalWidth) {
    requestAnimationFrame(() => {
      if (token === state.lb.loadToken) onLightboxImageLoad();
    });
  }
  syncHash(item.attempt.id);
  renderAcceptedStrip();
}

function onLightboxImageLoad() {
  els.lbLoading.hidden = true;
  els.lbImage.classList.add("is-ready");
  fitView();
}

function onLightboxImageError() {
  els.lbLoading.hidden = true;
  els.lbImage.classList.remove("is-ready");
  toast("Could not load the full-size image", "error");
}

function fitView() {
  if (!els.lightbox.open || !els.lbImage.naturalWidth) return;
  const rect = els.lbViewport.getBoundingClientRect();
  const scale = Math.min(
    (rect.width * 0.96) / els.lbImage.naturalWidth,
    (rect.height * 0.94) / els.lbImage.naturalHeight,
    1,
  );
  state.lb.fitScale = Math.max(0.02, scale);
  state.lb.scale = state.lb.fitScale;
  state.lb.x = 0;
  state.lb.y = 0;
  applyLightboxTransform();
}

function applyLightboxTransform() {
  const { scale, x, y } = state.lb;
  els.lbImage.style.transform = `translate(${x}px, ${y}px) scale(${scale})`;
  els.lbZoom.textContent = `${Math.round(scale * 100)}%`;
}

function zoomLightbox(factor, anchorX = 0, anchorY = 0) {
  if (!els.lightbox.open) return;
  const oldScale = state.lb.scale;
  const min = Math.max(0.02, state.lb.fitScale * 0.35);
  const next = clamp(oldScale * factor, min, 8);
  if (next === oldScale) return;
  const ratio = next / oldScale;
  state.lb.x = anchorX - (anchorX - state.lb.x) * ratio;
  state.lb.y = anchorY - (anchorY - state.lb.y) * ratio;
  state.lb.scale = next;
  applyLightboxTransform();
}

function toggleLightboxZoom() {
  if (!els.lightbox.open) return;
  if (state.lb.scale > state.lb.fitScale * 1.15) {
    fitView();
  } else {
    zoomLightbox((state.lb.fitScale * 2.8) / state.lb.scale);
  }
}

function updateLightboxDecision() {
  const hit = state.lb.id ? findAttempt(state.lb.id) : null;
  const decision = normalizeDecision(hit?.attempt.decision);
  els.lbKeep.classList.toggle("is-active", decision === "keep");
  els.lbCandidate.classList.toggle("is-active", decision === "candidate");
  els.lbFix.classList.toggle("is-active", decision === "fix");
  els.lbBlooper.classList.toggle("is-active", decision === "blooper");
  els.lbReject.classList.toggle("is-active", decision === "reject");
  els.lbClear.disabled = !decision;
  els.lbMask.disabled = decision !== "fix";
  els.lbStatus.textContent = decision === "keep" ? "ACCEPTED"
    : decision === "candidate" ? "CANDIDATE"
      : decision === "fix" ? "FIX"
        : decision === "blooper" ? "BLOOPER"
          : decision === "reject" ? "REJECTED" : "UNDECIDED";
  els.lbStatus.className = `lb-status${decision ? ` is-${decision}` : ""}`;
}

function navigateLightbox(delta) {
  const next = state.lb.index + delta;
  if (next < 0 || next >= state.lb.nav.length) return;
  showLightboxIndex(next);
}

function rebuildLightboxNav() {
  if (!state.lb.id) return;
  const hit = findAttempt(state.lb.id);
  if (!hit) { closeLightbox(); return; }
  const nav = [];
  for (const variant of hit.pose.variants || []) {
    for (const attempt of variant.attempts || []) nav.push({ attempt, pose: hit.pose, variant });
  }
  const index = nav.findIndex((item) => item.attempt.id === state.lb.id);
  if (index < 0) { closeLightbox(); return; }
  state.lb.nav = nav;
  state.lb.index = index;
  els.lbCounter.textContent = `${index + 1} / ${nav.length}`;
  els.lbPrev.disabled = index <= 0;
  els.lbNext.disabled = index >= nav.length - 1;
  updateLightboxDecision();
}

function closeLightbox() {
  if (!els.lightbox.open) return;
  closeContextMenu(false);
  els.lightbox.close();
}

function syncHash(id) {
  const base = `${location.pathname}${location.search}`;
  const target = id ? `${base}#img=${encodeURIComponent(id)}` : base;
  if (`${location.pathname}${location.search}${location.hash}` !== target) {
    history.replaceState(null, "", target);
  }
}

function openFromHash() {
  const match = location.hash.match(/^#img=([0-9a-f]{12,40})$/i);
  if (!match) return;
  const id = match[1];
  if (!state.attempts.has(id)) {
    if (state.data?.scanning) schedulePoll();
    return;
  }
  if (state.lb.id === id && els.lightbox.open) return;
  openLightbox(id, { updateHash: false });
}

/* =================================================================== help */
function openHelp() {
  const data = state.data;
  if (!data) return;
  const character = (data.characters || []).find((item) => item.id === data.selected);
  els.helpConfig.innerHTML = (
    `<b>config</b> ${escapeHtml(data.config_path)}<br>`
    + `<b>character</b> ${escapeHtml(character?.label || data.selected || "—")}<br>`
    + `<b>poses</b> ${data.poses.length} &nbsp; `
    + `<b>shots</b> ${data.totals.images} &nbsp; `
    + `<b>accepted</b> ${data.totals.kept} &nbsp; <b>rejected</b> ${data.totals.rejected}<br>`
    + `<b>scanned</b> ${escapeHtml(data.generated_at_iso || "not yet")}`
  );
  els.helpSources.innerHTML = (data.sources || []).map((source) => (
    `<div class="source-item${source.exists ? "" : " is-missing"}">`
    + `<span class="source-state">${source.exists ? "FOUND" : "MISSING"}</span>`
    + `<span>${escapeHtml(source.label)} · ${Number(source.matched) || 0} matched</span>`
    + `<span class="source-root" title="${escapeAttr(source.root)}">${escapeHtml(source.root)}</span>`
    + `</div>`
  )).join("") || `<div class="source-item is-missing"><span class="source-state">MISSING</span><span>no sources configured</span></div>`;
  const unmatched = data.unmatched || [];
  const hasUnmatched = unmatched.length > 0 || (data.unmatched_count || 0) > 0;
  els.helpUnmatched.hidden = !hasUnmatched;
  if (hasUnmatched) {
    els.helpUnmatched.innerHTML = (
      `<b class="reject-text">${Number(data.unmatched_count) || unmatched.length} unmatched file(s)</b>`
      + `<ul>${unmatched.map((item) => (
        `<li><code>${escapeHtml(item.file)}</code> — ${escapeHtml(item.reason)}</li>`
      )).join("")}</ul>`
    );
  }
  els.helpDataDir.textContent = `${data.data_dir}/decisions.db`;
  els.helpConfigPath.textContent = data.config_path;
  if (!els.helpDialog.open) els.helpDialog.showModal();
}

/* ============================================================== mask editor */
const MASK_EDITOR_MAX_WORK = 2048;
const MASK_SAVE_DEBOUNCE_MS = 900;
const maskSaveChains = new Map();

function maskFixList() {
  const list = [];
  for (const pose of state.data?.poses || []) {
    for (const variant of pose.variants || []) {
      for (const attempt of variant.attempts || []) {
        if (normalizeDecision(attempt.decision) === "fix") {
          list.push({ attempt, pose, variant });
        }
      }
    }
  }
  return list;
}

function meFlagDef(flagId) {
  return state.data?.fix_flags?.find((flag) => flag.id === flagId) || null;
}

function meFlagColor(flagId) {
  return meFlagDef(flagId)?.color || "#ffffff";
}

function cloneMeStrokes(strokes) {
  return strokes.map((stroke) => ({
    flag: stroke.flag,
    erase: Boolean(stroke.erase),
    size: Number(stroke.size) || 1,
    points: stroke.points.map((point) => [point[0], point[1]]),
  }));
}

function normalizeMeStroke(stroke) {
  if (!stroke || typeof stroke !== "object") return null;
  const points = Array.isArray(stroke.points)
    ? stroke.points.filter((point) => (
      Array.isArray(point) && point.length === 2
      && Number.isFinite(Number(point[0])) && Number.isFinite(Number(point[1]))
    )).map((point) => [Number(point[0]), Number(point[1])])
    : [];
  if (!points.length) return null;
  return {
    flag: String(stroke.flag || ""),
    erase: Boolean(stroke.erase),
    size: clamp(Number(stroke.size) || 1, 1, 2000),
    points,
  };
}

function applyMaskSummaryLocal(id, masked, categories) {
  const hit = findAttempt(id);
  if (!hit) return;
  hit.attempt.masked = Boolean(masked);
  hit.attempt.mask_categories = Array.isArray(categories) ? categories.slice() : [];
  $$(`.attempt[data-id="${escapeSelector(id)}"]`, els.grid).forEach((card) => {
    card.dataset.undecided = attemptIsUndecided(hit.attempt) ? "true" : "false";
    const chips = $(".mask-chips", card);
    if (chips) chips.innerHTML = maskChipsHtml(hit.attempt);
    const mark = $(".mask-mark", card);
    if (mark) mark.hidden = !hit.attempt.masked;
  });
  decorateMaskChips();
  updateCountsUI();
}

function updateMeHeader() {
  const me = state.me;
  if (!me.attempt) return;
  els.mePose.textContent = `POSE ${me.pose?.id ?? me.pose?.key ?? ""}`;
  els.meVariant.textContent = me.variant
    ? `${variantLetter((me.pose?.variants || []).indexOf(me.variant))} · ${me.variant.label}`
    : "";
  els.meVersion.textContent = me.attempt.version_label || "";
  els.meCounter.textContent = `${me.index + 1} / ${me.list.length}`;
  els.mePath.textContent = state.data?.mask_export_dir || "";
  els.mePath.title = me.attempt.path || "";
}

function updateMeNav() {
  const me = state.me;
  els.mePrev.disabled = me.index <= 0;
  els.meNext.disabled = me.index >= Math.max(0, me.list.length - 1);
}

function setMeStatus(text) {
  els.meStatus.textContent = text;
}

function updateMeUndoButtons() {
  const me = state.me;
  els.meUndo.disabled = !me.strokes.length;
  els.meRedo.disabled = !me.redo.length;
}

function renderMeFlags() {
  const me = state.me;
  const onImage = new Set(me.attempt?.mask_categories || []);
  if (!me.flags.length) {
    els.meFlags.innerHTML = `<span class="dim">no fix categories configured</span>`;
    return;
  }
  els.meFlags.innerHTML = me.flags.map((flag) => (
    `<button type="button" class="me-flag${flag.id === me.activeFlag ? " is-active" : ""}${onImage.has(flag.id) ? " is-on-image" : ""}"`
    + ` data-me-flag="${escapeAttr(flag.id)}"`
    + ` title="${escapeAttr(flag.label)}${onImage.has(flag.id) ? " — set on this shot" : ""}">`
    + `<span class="me-swatch"></span>`
    + `<span>${escapeHtml(flag.label)}</span></button>`
  )).join("");
  // CSP blocks inline style attributes, so apply the config color through CSSOM.
  $$(".me-flag", els.meFlags).forEach((button) => {
    const flag = me.flags.find((item) => item.id === button.dataset.meFlag);
    if (flag) button.style.setProperty("--flag-color", flag.color || "#ffffff");
  });
}

function setMeActiveFlag(flagId) {
  const me = state.me;
  if (!flagId || !me.flags.some((flag) => flag.id === flagId)) return;
  me.activeFlag = flagId;
  applyMeBrushForFlag(flagId);
  renderMeFlags();
  updateMeCursorAppearance();
}

function pickMeActiveFlag(attempt) {
  const me = state.me;
  const ids = me.flags.map((flag) => flag.id);
  if (!ids.length) {
    me.activeFlag = null;
    return;
  }
  const onImage = (attempt?.mask_categories || []).filter((id) => ids.includes(id));
  if (me.activeFlag && onImage.includes(me.activeFlag)) return;
  if (onImage.length) {
    me.activeFlag = onImage[0];
    return;
  }
  if (me.activeFlag && ids.includes(me.activeFlag)) return;
  me.activeFlag = ids[0];
}

function updateMeCursorAppearance() {
  const me = state.me;
  if (!me.activeFlag) {
    els.meBrushCursor.style.borderColor = "#ffffff";
    return;
  }
  els.meBrushCursor.style.borderColor = me.eraser ? "#ffffff" : meFlagColor(me.activeFlag);
}

function meClientToImage(clientX, clientY) {
  const me = state.me;
  const rect = els.meViewport.getBoundingClientRect();
  const centerX = rect.left + rect.width / 2;
  const centerY = rect.top + rect.height / 2;
  return {
    x: (clientX - centerX - me.x) / me.scale + me.width / 2,
    y: (clientY - centerY - me.y) / me.scale + me.height / 2,
  };
}

function clampMePoint(point) {
  const me = state.me;
  return {
    x: clamp(point.x, 0, Math.max(0, me.width - 0.001)),
    y: clamp(point.y, 0, Math.max(0, me.height - 0.001)),
  };
}

function updateMeCursorAt(point) {
  const me = state.me;
  me.lastPoint = point;
  const size = Math.max(2, me.brush);
  els.meBrushCursor.hidden = false;
  els.meBrushCursor.style.left = `${point.x}px`;
  els.meBrushCursor.style.top = `${point.y}px`;
  els.meBrushCursor.style.width = `${size}px`;
  els.meBrushCursor.style.height = `${size}px`;
}

function applyMeTransform() {
  const me = state.me;
  els.meStage.style.transform = `translate(${me.x}px, ${me.y}px) scale(${me.scale})`;
}

function fitMe() {
  const me = state.me;
  if (!me.width || !me.height) return;
  const rect = els.meViewport.getBoundingClientRect();
  const fit = Math.min((rect.width * 0.94) / me.width, (rect.height * 0.94) / me.height, 1);
  me.fitScale = Math.max(0.02, fit);
  me.scale = me.fitScale;
  me.x = 0;
  me.y = 0;
  applyMeTransform();
}

function zoomMe(factor, clientX, clientY) {
  const me = state.me;
  if (!me.loaded) return;
  const rect = els.meViewport.getBoundingClientRect();
  const anchorX = clientX - (rect.left + rect.width / 2);
  const anchorY = clientY - (rect.top + rect.height / 2);
  const min = Math.max(0.02, me.fitScale * 0.35);
  const next = clamp(me.scale * factor, min, 12);
  if (next === me.scale) return;
  const ratio = next / me.scale;
  me.x = anchorX - (anchorX - me.x) * ratio;
  me.y = anchorY - (anchorY - me.y) * ratio;
  me.scale = next;
  applyMeTransform();
}

function paintMeStrokeOnCanvas(stroke, points, lineWidth) {
  const me = state.me;
  const canvas = me.canvases.get(stroke.flag);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const color = meFlagColor(stroke.flag);
  ctx.save();
  ctx.globalCompositeOperation = stroke.erase ? "destination-out" : "source-over";
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = Math.max(1, lineWidth);
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  if (points.length === 1) {
    ctx.beginPath();
    ctx.arc(points[0][0], points[0][1], Math.max(0.5, lineWidth / 2), 0, Math.PI * 2);
    ctx.fill();
  } else {
    ctx.beginPath();
    ctx.moveTo(points[0][0], points[0][1]);
    for (let index = 1; index < points.length; index += 1) {
      ctx.lineTo(points[index][0], points[index][1]);
    }
    ctx.stroke();
  }
  ctx.restore();
}

function paintMeStroke(stroke) {
  const me = state.me;
  const k = me.workScale;
  paintMeStrokeOnCanvas(
    stroke,
    stroke.points.map(([x, y]) => [x * k, y * k]),
    Math.max(1, stroke.size * k),
  );
}

function paintMeSegment(stroke, x0, y0, x1, y1) {
  const me = state.me;
  const k = me.workScale;
  paintMeStrokeOnCanvas(
    stroke,
    [[x0 * k, y0 * k], [x1 * k, y1 * k]],
    Math.max(1, stroke.size * k),
  );
}

function renderMeStrokes() {
  const me = state.me;
  for (const canvas of me.canvases.values()) {
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);
  }
  for (const stroke of me.strokes) paintMeStroke(stroke);
  updateMeUndoButtons();
}

function setupMeStage() {
  const me = state.me;
  me.workScale = Math.min(1, MASK_EDITOR_MAX_WORK / Math.max(me.width, me.height, 1));
  me.workW = Math.max(1, Math.round(me.width * me.workScale));
  me.workH = Math.max(1, Math.round(me.height * me.workScale));
  els.meStage.style.width = `${me.width}px`;
  els.meStage.style.height = `${me.height}px`;
  els.meStage.hidden = false;
  els.meEmpty.hidden = true;
  els.meMaskLayers.replaceChildren();
  me.canvases = new Map();
  for (const flag of me.flags) {
    const canvas = document.createElement("canvas");
    canvas.width = me.workW;
    canvas.height = me.workH;
    canvas.className = "me-mask-layer";
    canvas.dataset.flag = flag.id;
    els.meMaskLayers.append(canvas);
    me.canvases.set(flag.id, canvas);
  }
  fitMe();
}

function loadMeImage(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve({ width: image.naturalWidth, height: image.naturalHeight });
    image.onerror = () => reject(new Error("could not load image"));
    image.src = url;
  });
}

function markMeDirty() {
  const me = state.me;
  me.editVersion += 1;
  me.dirty = true;
  setMeStatus("UNSAVED");
}

function scheduleMeSave() {
  const me = state.me;
  if (me.saveTimer) clearTimeout(me.saveTimer);
  me.saveTimer = setTimeout(() => {
    me.saveTimer = null;
    saveCurrentMask();
  }, MASK_SAVE_DEBOUNCE_MS);
}

function postMask(id, strokes) {
  const previous = maskSaveChains.get(id) || Promise.resolve();
  const run = previous.catch(() => {}).then(async () => {
    const response = await postJson("/api/mask", { id, strokes });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try { message = (await response.json()).error || message; } catch (_) { /* ignore */ }
      throw new Error(message);
    }
    return response.json();
  });
  maskSaveChains.set(id, run);
  const cleanup = () => {
    if (maskSaveChains.get(id) === run) maskSaveChains.delete(id);
  };
  run.then(cleanup, cleanup);
  return run;
}

function saveCurrentMask({ force = false } = {}) {
  const me = state.me;
  if (!me.id) return Promise.resolve(null);
  if (!force && !me.dirty) return Promise.resolve(null);
  if (me.saveTimer) {
    clearTimeout(me.saveTimer);
    me.saveTimer = null;
  }
  const id = me.id;
  const version = me.editVersion;
  const strokes = cloneMeStrokes(me.strokes);
  me.dirty = false;
  setMeStatus("SAVING…");
  return postMask(id, strokes).then((result) => {
    const hit = findAttempt(id);
    if (hit) applyMaskSummaryLocal(id, result.masked, result.mask_categories);
    if (me.id === id) {
      renderMeFlags();
      els.mePath.textContent = result.dir || els.mePath.textContent;
      els.mePath.title = result.dir || els.mePath.title;
      const files = Array.isArray(result.files) ? result.files.length : 0;
      if (me.editVersion === version) {
        me.dirty = false;
        setMeStatus(result.masked
          ? `SAVED · ${files} file${files === 1 ? "" : "s"}`
          : "MASK CLEARED");
      } else {
        me.dirty = true;
        setMeStatus("UNSAVED");
      }
    }
    return result;
  }).catch((error) => {
    if (me.id === id) {
      me.dirty = true;
      setMeStatus("SAVE FAILED");
    }
    toast(`Could not save mask: ${error.message}`, "error");
    return null;
  });
}

function flushCurrentMask() {
  const me = state.me;
  if (me.saveTimer) {
    clearTimeout(me.saveTimer);
    me.saveTimer = null;
  }
  if (!me.id || !me.dirty) return Promise.resolve(null);
  return saveCurrentMask({ force: true });
}

async function loadMaskEntry(index) {
  const me = state.me;
  const item = me.list[index];
  if (!item) return;
  flushCurrentMask();
  me.loadToken += 1;
  const token = me.loadToken;
  me.index = index;
  me.id = item.attempt.id;
  me.attempt = item.attempt;
  me.pose = item.pose;
  me.variant = item.variant;
  state.refCardId = me.id;
  refreshReferenceContext();
  me.strokes = [];
  me.redo = [];
  me.stroke = null;
  me.pan = null;
  me.loaded = false;
  me.dirty = false;
  me.editVersion += 1;
  me.flags = fixFlagDefs();
  pickMeActiveFlag(item.attempt);
  applyMeBrushForFlag(me.activeFlag);
  updateMeHeader();
  updateMeNav();
  renderMeFlags();
  updateMeCursorAppearance();
  els.meEmpty.hidden = true;
  els.meStage.hidden = true;
  els.meBrushCursor.hidden = true;
  setMeStatus("LOADING…");
  els.meImage.alt = `${item.pose.label} ${item.variant.label} ${item.attempt.version_label}`;
  els.meImage.src = item.attempt.full;
  let dimensions;
  try {
    dimensions = await loadMeImage(item.attempt.full);
  } catch (_) {
    if (token === me.loadToken) setMeStatus("IMAGE FAILED");
    return;
  }
  if (token !== me.loadToken) return;
  let strokes = [];
  try {
    const response = await fetch(`/api/mask/${item.attempt.id}`, { cache: "no-store" });
    if (response.ok) {
      const data = await response.json();
      if (Array.isArray(data.strokes)) strokes = data.strokes;
    }
  } catch (_) { /* start with a blank mask */ }
  if (token !== me.loadToken) return;
  const known = new Set(me.flags.map((flag) => flag.id));
  me.width = dimensions.width;
  me.height = dimensions.height;
  me.strokes = strokes.map(normalizeMeStroke).filter((stroke) => stroke && known.has(stroke.flag));
  me.redo = [];
  me.loaded = true;
  setupMeStage();
  renderMeStrokes();
  setMeStatus(me.strokes.length ? "LOADED" : "NEW MASK");
  updateMeCursorAppearance();
}

function openMaskEditor(startId = null) {
  const me = state.me;
  if (!state.data) return;
  closeContextMenu(false);
  if (els.lightbox.open) closeLightbox();
  me.list = maskFixList();
  me.flags = fixFlagDefs();
  me.index = 0;
  if (!els.maskEditor.open) els.maskEditor.showModal();
  me.open = true;
  updateReferenceHost();
  if (!me.list.length) {
    me.id = null;
    me.attempt = null;
    me.pose = null;
    me.variant = null;
    me.loaded = false;
    me.strokes = [];
    els.meStage.hidden = true;
    els.meEmpty.hidden = false;
    els.meCounter.textContent = "0 / 0";
    els.mePose.textContent = "";
    els.meVariant.textContent = "";
    els.meVersion.textContent = "";
    els.mePath.textContent = state.data.mask_export_dir || "";
    els.mePath.title = els.mePath.textContent;
    els.meFlags.innerHTML = "";
    setMeStatus("NO FIX SHOTS");
    updateMeNav();
    updateMeUndoButtons();
    refreshReferenceContext();
    return;
  }
  let index = 0;
  if (startId) {
    const found = me.list.findIndex((item) => item.attempt.id === startId);
    if (found >= 0) index = found;
  }
  me.index = index;
  loadMaskEntry(index);
}

function closeMaskEditor() {
  const me = state.me;
  flushCurrentMask();
  if (me.saveTimer) {
    clearTimeout(me.saveTimer);
    me.saveTimer = null;
  }
  me.open = false;
  if (els.maskEditor.open) els.maskEditor.close();
}

function onMaskClose() {
  const me = state.me;
  flushCurrentMask();
  me.open = false;
  me.stroke = null;
  me.pan = null;
  setMePanMode(false);
  els.meBrushCursor.hidden = true;
  els.meViewport.classList.remove("is-panning");
  updateReferenceHost();
  refreshReferenceContext();
}

function goMask(delta) {
  const me = state.me;
  const next = me.index + delta;
  if (next < 0 || next >= me.list.length) return;
  loadMaskEntry(next);
}

function meUndo() {
  const me = state.me;
  if (!me.strokes.length) return;
  me.redo.push(me.strokes.pop());
  renderMeStrokes();
  markMeDirty();
  scheduleMeSave();
}

function meRedo() {
  const me = state.me;
  if (!me.redo.length) return;
  me.strokes.push(me.redo.pop());
  renderMeStrokes();
  markMeDirty();
  scheduleMeSave();
}

function setMeEraser(value) {
  const me = state.me;
  me.eraser = Boolean(value);
  els.meEraser.classList.toggle("is-active", me.eraser);
  els.meEraser.setAttribute("aria-pressed", String(me.eraser));
  updateMeCursorAppearance();
}

function setMeBrush(value, { persist = true } = {}) {
  const me = state.me;
  me.brush = clamp(Math.round(Number(value) || 24), 1, 240);
  els.meBrush.value = String(me.brush);
  els.meBrushSize.textContent = String(me.brush);
  if (persist && me.activeFlag) {
    me.brushSizes[me.activeFlag] = me.brush;
    saveMeBrushSizes();
  }
  if (me.lastPoint) updateMeCursorAt(me.lastPoint);
}

function applyMeBrushForFlag(flagId) {
  const stored = flagId ? Number(state.me.brushSizes[flagId]) : 0;
  setMeBrush(Number.isFinite(stored) && stored > 0 ? stored : 24, { persist: false });
}

function loadMeBrushSizes() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE.meBrushSizes) || "");
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      const sizes = {};
      for (const [flagId, value] of Object.entries(parsed)) {
        const size = Number(value);
        if (Number.isFinite(size) && size > 0) {
          sizes[flagId] = clamp(Math.round(size), 1, 240);
        }
      }
      return sizes;
    }
  } catch (_) { /* ignore */ }
  return {};
}

function saveMeBrushSizes() {
  try {
    localStorage.setItem(STORAGE.meBrushSizes, JSON.stringify(state.me.brushSizes));
  } catch (_) { /* ignore */ }
}

function setMePanMode(active) {
  const me = state.me;
  me.spaceDown = Boolean(active);
  els.meViewport.classList.toggle("is-space-pan", me.spaceDown);
  if (me.spaceDown) {
    els.meBrushCursor.hidden = true;
  } else if (me.open && me.loaded && me.lastPoint && !me.pan) {
    updateMeCursorAt(me.lastPoint);
  }
}

function onMePointerDown(event) {
  const me = state.me;
  if (!me.open || !me.loaded) return;
  if (me.saveTimer) {
    clearTimeout(me.saveTimer);
    me.saveTimer = null;
  }
  if (event.button === 2 || event.button === 1 || (event.button === 0 && me.spaceDown)) {
    event.preventDefault();
    me.pan = { startX: event.clientX, startY: event.clientY, originX: me.x, originY: me.y };
    els.meViewport.setPointerCapture?.(event.pointerId);
    els.meViewport.classList.add("is-panning");
    els.meBrushCursor.hidden = true;
    return;
  }
  if (event.button !== 0) return;
  if (!me.activeFlag) {
    toast("No fix category configured to paint", "error");
    return;
  }
  event.preventDefault();
  const point = clampMePoint(meClientToImage(event.clientX, event.clientY));
  const stroke = {
    flag: me.activeFlag,
    erase: me.eraser,
    size: me.brush,
    points: [[point.x, point.y]],
  };
  me.strokes.push(stroke);
  me.redo = [];
  me.stroke = stroke;
  paintMeStroke(stroke);
  updateMeCursorAt(point);
  markMeDirty();
  updateMeUndoButtons();
  els.meViewport.setPointerCapture?.(event.pointerId);
}

function onMePointerMove(event) {
  const me = state.me;
  if (!me.open) return;
  if (me.pan) {
    me.x = me.pan.originX + (event.clientX - me.pan.startX);
    me.y = me.pan.originY + (event.clientY - me.pan.startY);
    applyMeTransform();
    event.preventDefault();
    return;
  }
  if (me.stroke) {
    const events = typeof event.getCoalescedEvents === "function"
      ? event.getCoalescedEvents()
      : [event];
    let last = me.stroke.points[me.stroke.points.length - 1];
    for (const sample of events) {
      const point = clampMePoint(meClientToImage(sample.clientX, sample.clientY));
      if (Math.abs(point.x - last[0]) + Math.abs(point.y - last[1]) < 0.35) continue;
      paintMeSegment(me.stroke, last[0], last[1], point.x, point.y);
      me.stroke.points.push([point.x, point.y]);
      last = [point.x, point.y];
    }
    updateMeCursorAt({ x: last[0], y: last[1] });
    markMeDirty();
    event.preventDefault();
    return;
  }
  if (me.loaded) {
    updateMeCursorAt(clampMePoint(meClientToImage(event.clientX, event.clientY)));
  }
}

function endMePointer() {
  const me = state.me;
  if (me.pan) {
    me.pan = null;
    els.meViewport.classList.remove("is-panning");
  }
  if (me.stroke) {
    me.stroke = null;
    scheduleMeSave();
    updateMeUndoButtons();
  }
}

function onMeWheel(event) {
  const me = state.me;
  if (!me.open || !me.loaded) return;
  event.preventDefault();
  zoomMe(Math.exp(-event.deltaY * 0.0014), event.clientX, event.clientY);
  updateMeCursorAt(clampMePoint(meClientToImage(event.clientX, event.clientY)));
}

function onMaskKeydown(event) {
  const me = state.me;
  if (!me.open) return;
  const target = event.target;
  const typing = target instanceof Element
    && Boolean(target.closest(
      "input:not([type='range']):not([type='button']):not([type='checkbox']), select, textarea, [contenteditable='true']"
    ));
  const key = event.key.toLowerCase();
  if ((event.ctrlKey || event.metaKey) && key === "s") {
    event.preventDefault();
    saveCurrentMask({ force: true });
    return;
  }
  if ((event.ctrlKey || event.metaKey) && key === "z") {
    event.preventDefault();
    if (event.shiftKey) meRedo();
    else meUndo();
    return;
  }
  if (key === "escape") {
    event.preventDefault();
    closeMaskEditor();
    return;
  }
  if (typing) return;
  if (key === "e") {
    event.preventDefault();
    setMeEraser(!me.eraser);
    return;
  }
  if (key === "0") {
    event.preventDefault();
    fitMe();
    return;
  }
  if (event.shiftKey && event.key === "ArrowLeft") {
    event.preventDefault();
    cycleAccepted(-1);
    return;
  }
  if (event.shiftKey && event.key === "ArrowRight") {
    event.preventDefault();
    cycleAccepted(1);
    return;
  }
  if (event.key === "ArrowLeft") {
    event.preventDefault();
    goMask(-1);
    return;
  }
  if (event.key === "ArrowRight") {
    event.preventDefault();
    goMask(1);
    return;
  }
  if (key === "[") {
    event.preventDefault();
    setMeBrush(me.brush - Math.max(1, Math.round(me.brush * 0.15)));
    return;
  }
  if (key === "]") {
    event.preventDefault();
    setMeBrush(me.brush + Math.max(1, Math.round(me.brush * 0.15)));
    return;
  }
  // The same configured problem keys used for tagging select the brush here.
  const flagDef = fixFlagKeyMap().get(key);
  if (flagDef) {
    event.preventDefault();
    setMeActiveFlag(flagDef.id);
  }
}

function initMaskEditor() {
  els.maskOpen.addEventListener("click", () => openMaskEditor());
  els.meClose.addEventListener("click", closeMaskEditor);
  els.meSave.addEventListener("click", () => saveCurrentMask({ force: true }));
  els.mePrev.addEventListener("click", () => goMask(-1));
  els.meNext.addEventListener("click", () => goMask(1));
  els.meUndo.addEventListener("click", meUndo);
  els.meRedo.addEventListener("click", meRedo);
  els.meFit.addEventListener("click", fitMe);
  els.meEraser.addEventListener("click", () => setMeEraser(!state.me.eraser));
  els.meBrush.addEventListener("input", () => setMeBrush(els.meBrush.value));
  els.meFlags.addEventListener("click", (event) => {
    const button = event.target.closest("[data-me-flag]");
    if (button) setMeActiveFlag(button.dataset.meFlag);
  });
  els.meViewport.addEventListener("pointerdown", onMePointerDown);
  els.meViewport.addEventListener("pointermove", onMePointerMove);
  els.meViewport.addEventListener("pointerup", endMePointer);
  els.meViewport.addEventListener("pointercancel", endMePointer);
  els.meViewport.addEventListener("pointerleave", () => {
    if (!state.me.stroke && !state.me.pan) els.meBrushCursor.hidden = true;
  });
  els.meViewport.addEventListener("wheel", onMeWheel, { passive: false });
  els.meViewport.addEventListener("contextmenu", (event) => event.preventDefault());
  els.meImage.addEventListener("error", () => {
    if (state.me.open) {
      setMeStatus("IMAGE FAILED");
      toast("Could not load the Fix image", "error");
    }
  });
  els.maskEditor.addEventListener("keydown", onMaskKeydown);
  document.addEventListener("keydown", (event) => {
    const me = state.me;
    if (!me.open || event.code !== "Space") return;
    const target = event.target;
    const textEntry = target instanceof Element
      && Boolean(target.closest(
        "textarea, [contenteditable='true'], input:not([type='range']):not([type='button']):not([type='checkbox'])"
      ));
    if (textEntry) return;
    event.preventDefault();
    if (!event.repeat) setMePanMode(true);
  });
  document.addEventListener("keyup", (event) => {
    if (event.code === "Space") setMePanMode(false);
  });
  window.addEventListener("blur", () => setMePanMode(false));
  els.maskEditor.addEventListener("cancel", (event) => {
    event.preventDefault();
    closeMaskEditor();
  });
  els.maskEditor.addEventListener("close", onMaskClose);
  window.addEventListener("resize", () => {
    const me = state.me;
    if (!me.open || !me.loaded) return;
    if (Math.abs(me.scale - me.fitScale) < 0.01) fitMe();
  });
  setMeBrush(els.meBrush.value);
  setMeEraser(false);
}

/* ============================================================ event wiring */
function setFilter(filter) {
  if (!FILTERS.has(filter)) return;
  if (filter === "reject" && !state.showRejected) {
    state.showRejected = true;
    try { localStorage.setItem(STORAGE.showRejected, "1"); } catch (_) { /* ignore */ }
  }
  state.filter = filter;
  try { localStorage.setItem(STORAGE.filter, filter); } catch (_) { /* ignore */ }
  applyFilter();
}

function cleanupCardDrag() {
  state.dragId = null;
  state.suppressClickUntil = Date.now() + 250;
  $$(".attempt.is-drag-source", els.grid).forEach((card) => card.classList.remove("is-drag-source"));
  $$(".leaf.is-drop-target", els.grid).forEach((leaf) => leaf.classList.remove("is-drop-target"));
  document.body.classList.remove("is-dragging-card");
}

function handleGridClick(event) {
  if (Date.now() < state.suppressClickUntil) return;
  const action = event.target.closest("[data-action]");
  if (action) {
    const name = action.dataset.action;
    if (name === "refresh") refreshLibrary();
    else if (name === "retry") loadLibrary({ initial: true });
    else if (name === "help") openHelp();
    return;
  }
  const scrollButton = event.target.closest("[data-scroll], [data-latest]");
  if (scrollButton) {
    const strip = $(".filmstrip", scrollButton.closest(".leaf"));
    if (!strip) return;
    if (scrollButton.hasAttribute("data-latest")) {
      const latest = strip.querySelector(".latest-badge")?.closest(".attempt");
      if (latest && !latest.hidden) {
        latest.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
      } else {
        strip.scrollTo({ left: 0, behavior: "smooth" });
      }
    } else {
      const direction = Number(scrollButton.dataset.scroll) || 1;
      strip.scrollBy({ left: direction * Math.max(180, strip.clientWidth * 0.75), behavior: "smooth" });
    }
    return;
  }
  const attempt = event.target.closest(".attempt");
  if (attempt && attempt.dataset.id) openLightbox(attempt.dataset.id);
}

function handleGridKeydown(event) {
  const rail = event.target.closest(".leaf-rail");
  if (rail && (event.key === "Enter" || event.key === " ")) {
    event.preventDefault();
    toggleMinimized(rail.closest(".leaf").dataset.variantKey);
    return;
  }
  const attempt = event.target.closest(".attempt");
  if (!attempt) return;
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    openLightbox(attempt.dataset.id);
  } else if (event.key === "ContextMenu" || (event.shiftKey && event.key === "F10")) {
    event.preventDefault();
    const rect = attempt.getBoundingClientRect();
    openContextMenu(attempt.dataset.id, rect.left + 12, rect.top + 12, attempt);
  }
}

function onSplitterDown(event) {
  const splitter = event.target.closest(".splitter");
  if (!splitter || event.button !== 0 || state.solo || splitter.classList.contains("is-inert")) return;
  const row = splitter.closest(".pose-row");
  const leaves = $$(".leaf", row);
  const index = Number(splitter.dataset.split);
  if (!leaves[index] || !leaves[index + 1]) return;
  event.preventDefault();
  splitter.setPointerCapture?.(event.pointerId);
  const widths = leaves.map((leaf) => leaf.getBoundingClientRect().width);
  if (!state.collapsed.size) state.preCollapseWeights = state.weights.slice();
  state.splitDrag = {
    splitter, leaves, index, startX: event.clientX,
    startWidths: widths,
    startCollapsed: new Set(state.collapsed),
  };
  state.weights = widths.slice();
  splitter.classList.add("is-dragging");
  document.body.classList.add("is-resizing");
}

function onSplitterMove(event) {
  const drag = state.splitDrag;
  if (!drag) return;
  const dx = event.clientX - drag.startX;
  const widths = drag.startWidths.slice();
  const n = widths.length;
  const isCollapsedAtStart = (j) => drag.startCollapsed.has(drag.leaves[j].dataset.variantKey);
  let leftVisible = -1;
  for (let j = drag.index; j >= 0; j -= 1) {
    if (!isCollapsedAtStart(j)) { leftVisible = j; break; }
  }
  let rightVisible = -1;
  for (let j = drag.index + 1; j < n; j += 1) {
    if (!isCollapsedAtStart(j)) { rightVisible = j; break; }
  }
  if (dx > 0 && leftVisible >= 0) {
    // Dragging right grows the nearest visible left leaf and consumes leaves
    // to the right, skipping already-collapsed ones.
    let remaining = dx;
    for (let j = drag.index + 1; j < n && remaining > 0; j += 1) {
      if (isCollapsedAtStart(j)) continue;
      const take = Math.min(Math.max(0, widths[j] - RAIL_WIDTH), remaining);
      if (take <= 0) continue;
      widths[j] -= take;
      widths[leftVisible] += take;
      remaining -= take;
    }
  } else if (dx < 0 && rightVisible >= 0) {
    // Dragging left grows the nearest visible right leaf and consumes leaves
    // to the left, skipping already-collapsed ones.
    let remaining = -dx;
    for (let j = drag.index; j >= 0 && remaining > 0; j -= 1) {
      if (isCollapsedAtStart(j)) continue;
      const take = Math.min(Math.max(0, widths[j] - RAIL_WIDTH), remaining);
      if (take <= 0) continue;
      widths[j] -= take;
      widths[rightVisible] += take;
      remaining -= take;
    }
  }
  const collapsed = new Set(drag.startCollapsed);
  drag.leaves.forEach((leaf, index) => {
    if (widths[index] <= 0.5) {
      widths[index] = 0;
      collapsed.add(leaf.dataset.variantKey);
    }
  });
  state.weights = widths;
  state.collapsed = collapsed;
  applyCollapse();
  applyWeights();
}

function onSplitterUp() {
  const drag = state.splitDrag;
  if (!drag) return;
  state.splitDrag = null;
  drag.splitter.classList.remove("is-dragging");
  document.body.classList.remove("is-resizing");
  if (!state.collapsed.size && !state.minimized.size) saveWeights();
  else if (!state.preCollapseWeights) state.preCollapseWeights = state.weights.slice();
  updateAllScrollButtons();
}

function onRailDown(event) {
  const rail = event.target.closest(".leaf-rail");
  if (!rail || event.button !== 0 || state.solo || rail.classList.contains("is-edge")) return;
  const leaf = rail.closest(".leaf");
  const row = rail.closest(".pose-row");
  const leaves = $$(".leaf", row);
  const index = leaves.indexOf(leaf);
  if (index <= 0) return;
  let leftIndex = -1;
  for (let j = index - 1; j >= 0; j -= 1) {
    if (getComputedStyle(leaves[j]).display !== "none") {
      leftIndex = j;
      break;
    }
  }
  if (leftIndex < 0) return;
  const widths = leaves.map((item) => item.getBoundingClientRect().width);
  rail.setPointerCapture?.(event.pointerId);
  state.railDrag = {
    rail, leaf, row, leaves,
    keys: leaves.map((item) => item.dataset.variantKey),
    index,
    leftIndex,
    startX: event.clientX,
    startWidths: widths,
    startMinimized: new Set(state.minimized),
    startCollapsed: new Set(state.collapsed),
    activated: false,
  };
}

function updateRailMinimized(key, width, startWidth) {
  if (width <= RAIL_WIDTH + 2) {
    if (!state.minimized.has(key)) {
      if (startWidth > RAIL_WIDTH + 2 || !state.minimizeRestore.has(key)) {
        state.minimizeRestore.set(key, startWidth);
      }
      state.minimized.add(key);
    }
  } else {
    state.minimized.delete(key);
  }
}

function nextVisibleLeaf(leaves, from, step) {
  for (let index = from + step; index >= 0 && index < leaves.length; index += step) {
    if (getComputedStyle(leaves[index]).display !== "none") return index;
  }
  return -1;
}

function onRailMove(event) {
  const drag = state.railDrag;
  if (!drag) return;
  const dx = event.clientX - drag.startX;
  if (!drag.activated) {
    if (Math.abs(dx) < 4) return;
    drag.activated = true;
    drag.rail.classList.add("is-dragging");
    document.body.classList.add("is-resizing");
  }
  event.preventDefault();
  const leftIndex = drag.leftIndex;
  const index = drag.index;
  const widths = drag.startWidths.slice();
  const changed = new Set([leftIndex, index]);
  const min = RAIL_WIDTH;

  if (dx > 0) {
    // Move the boundary right: the previous leaf grows, this one shrinks.
    // Once this leaf is closed to its title bar, keep pushing the next
    // boundary so the contacting leaf on the right also gives up width.
    const capacity = Math.max(0, widths[index] - min);
    const shrink = Math.min(dx, capacity);
    widths[index] -= shrink;
    widths[leftIndex] += shrink;
    let extra = dx - shrink;
    let cursor = index;
    while (extra > 0) {
      const next = nextVisibleLeaf(drag.leaves, cursor, 1);
      if (next < 0) break;
      changed.add(next);
      const take = Math.min(Math.max(0, widths[next] - min), extra);
      widths[next] -= take;
      widths[leftIndex] += take;
      extra -= take;
      cursor = next;
      if (widths[next] > min) break;
    }
  } else if (dx < 0) {
    // Move the boundary left: the previous leaf shrinks, this one grows.
    // Once the previous leaf is closed, keep pushing the boundary before
    // it so the contacting leaf on the left also gives up width.
    const capacity = Math.max(0, widths[leftIndex] - min);
    const shrink = Math.min(-dx, capacity);
    widths[leftIndex] -= shrink;
    widths[index] += shrink;
    let extra = -dx - shrink;
    let cursor = leftIndex;
    while (extra > 0) {
      const prev = nextVisibleLeaf(drag.leaves, cursor, -1);
      if (prev < 0) break;
      changed.add(prev);
      const take = Math.min(Math.max(0, widths[prev] - min), extra);
      widths[prev] -= take;
      widths[index] += take;
      extra -= take;
      cursor = prev;
      if (widths[prev] > min) break;
    }
  }

  state.weights = widths;
  state.collapsed = new Set(drag.startCollapsed);
  for (const changedIndex of changed) {
    updateRailMinimized(drag.keys[changedIndex], widths[changedIndex], drag.startWidths[changedIndex]);
  }
  applyCollapse();
  applyWeights();
}

function onRailUp(event) {
  const drag = state.railDrag;
  if (!drag) return;
  if (drag.activated) {
    drag.rail.classList.remove("is-dragging");
    document.body.classList.remove("is-resizing");
    state.suppressClickUntil = Date.now() + 250;
    if (!state.collapsed.size && !state.minimized.size) saveWeights();
    updateAllScrollButtons();
  }
  state.railDrag = null;
}

function updateAllScrollButtons() {
  $$(".filmstrip", els.grid).forEach(updateScrollButtons);
}

function showMasterReference(index) {
  const refs = state.references;
  state.refPreviewAcceptedId = null;
  if (!refs.length) {
    state.refIndex = 0;
    state.refId = null;
    els.lbRefImage.hidden = true;
    els.lbRefImage.removeAttribute("src");
    els.lbRefEmpty.hidden = false;
    els.lbRefLabel.textContent = "";
    els.lbRefLabel.title = "";
    els.lbRefCount.textContent = "";
    els.lbRefMode.textContent = "MASTER";
    els.lbRefMode.classList.remove("is-accepted", "is-candidate");
    $$(".ref-thumb").forEach((thumb) => thumb.classList.remove("is-active"));
    $$(".ref-accepted-thumb").forEach((thumb) => thumb.classList.remove("is-active"));
    return;
  }
  const next = Math.max(0, Math.min(refs.length - 1, index));
  const ref = refs[next];
  state.refIndex = next;
  state.refId = ref.id;
  els.lbRefImage.hidden = false;
  els.lbRefEmpty.hidden = true;
  if (els.lbRefImage.getAttribute("src") !== ref.url) {
    els.lbRefImage.src = ref.url;
  }
  els.lbRefImage.alt = `Master reference: ${ref.label}`;
  els.lbRefLabel.textContent = ref.label;
  els.lbRefLabel.title = ref.path || ref.label;
  els.lbRefCount.textContent = `${next + 1} / ${refs.length}`;
  els.lbRefMode.textContent = "MASTER";
  els.lbRefMode.classList.remove("is-accepted", "is-candidate");
  $$(".ref-thumb", els.lbRefThumbs).forEach((thumb, thumbIndex) => {
    thumb.classList.toggle("is-active", thumbIndex === next);
  });
  $$(".ref-accepted-thumb").forEach((thumb) => thumb.classList.remove("is-active"));
}

function preferredReferenceIndex(variantKey) {
  if (!variantKey) return -1;
  return state.references.findIndex((ref) => (
    Array.isArray(ref.variants) && ref.variants.includes(variantKey)
  ));
}

function setReference(index, { manual = true } = {}) {
  if (manual) state.refManual = true;
  state.refPreviewAcceptedId = null;
  showMasterReference(index);
  renderAcceptedStrip();
}

function referenceAttemptStatus(attempt) {
  return attempt.decision === "candidate" ? "CANDIDATE" : "ACCEPTED";
}

function displayAcceptedReference(context, attempt, index) {
  const status = referenceAttemptStatus(attempt);
  state.refPreviewAcceptedId = attempt.id;
  els.lbRefImage.hidden = false;
  els.lbRefEmpty.hidden = true;
  if (els.lbRefImage.getAttribute("src") !== attempt.full) {
    els.lbRefImage.src = attempt.full;
  }
  els.lbRefImage.alt = `${status} shot: ${attempt.version_label}`;
  const category = `${context.hit.pose.label} · ${context.hit.variant.label}`;
  els.lbRefLabel.textContent = `${status} · ${category} · ${attempt.version_label}`;
  els.lbRefLabel.title = attempt.path || attempt.name;
  els.lbRefCount.textContent = `${index + 1} / ${context.accepted.length}`;
  els.lbRefMode.textContent = status;
  els.lbRefMode.classList.toggle("is-accepted", status === "ACCEPTED");
  els.lbRefMode.classList.toggle("is-candidate", status === "CANDIDATE");
  $$(".ref-thumb", els.lbRefThumbs).forEach((thumb) => thumb.classList.remove("is-active"));
  $$(".ref-accepted-thumb", els.lbRefAcceptedThumbs).forEach((thumb) => {
    thumb.classList.toggle("is-active", thumb.dataset.acceptedId === attempt.id);
  });
}

function previewAcceptedReference(id) {
  const context = acceptedCategoryContext();
  if (!context) return false;
  const index = context.accepted.findIndex((attempt) => attempt.id === id);
  if (index < 0) return false;
  displayAcceptedReference(context, context.accepted[index], index);
  return true;
}

function syncReferencePreview() {
  if (state.refPreviewAcceptedId && previewAcceptedReference(state.refPreviewAcceptedId)) {
    return;
  }
  if (state.references.length) showMasterReference(state.refIndex);
  else showMasterReference(0);
}

function referenceContextId() {
  if (state.me.open) return state.me.id;
  if (els.lightbox.open) return state.lb.id;
  return state.refCardId;
}

function activeReferenceHost() {
  if (state.me.open) return els.refHostMask;
  if (els.lightbox.open) return els.lbStage;
  return els.refHostMain;
}

function updateReferenceHost() {
  const host = activeReferenceHost();
  if (!host) return;
  if (els.lbRefPanel.parentElement !== host) {
    host.append(els.lbRefTab, els.lbRefPanel);
  }
  document.body.classList.toggle("ref-in-main", host === els.refHostMain);
  document.body.classList.toggle("ref-in-mask", host === els.refHostMask);
  document.body.classList.toggle("ref-in-lightbox", host === els.lbStage);
  document.body.classList.toggle("ref-main-open", host === els.refHostMain && state.refPanelOpen);
  if (state.refWidth) applyReferenceWidth(state.refWidth, { persist: false });
}

function refreshReferenceContext() {
  if (!state.refPanelOpen) return;
  renderAcceptedStrip();
  if (state.refManual || state.refPreviewAcceptedId) return;
  const id = referenceContextId();
  const hit = id ? findAttempt(id) : null;
  const preferred = hit ? preferredReferenceIndex(hit.variant.key) : -1;
  if (preferred >= 0 && preferred !== state.refIndex) {
    setReference(preferred, { manual: false });
  }
}

function acceptedCategoryContext() {
  const hit = referenceContextId() ? findAttempt(referenceContextId()) : null;
  if (!hit) return null;
  const accepted = (hit.variant.attempts || []).filter(
    (attempt) => attempt.decision === "keep" || attempt.decision === "candidate"
  );
  return { hit, accepted };
}

function renderAcceptedStrip() {
  const context = acceptedCategoryContext();
  els.lbRefAccepted.hidden = !context;
  if (!context) {
    state.refPreviewAcceptedId = null;
    els.lbRefAcceptedCount.textContent = "0";
    els.lbRefAcceptedThumbs.replaceChildren();
    els.lbRefAcceptedLabel.textContent = "NO CANDIDATES OR ACCEPTED SHOTS";
    els.lbRefAcceptedPrev.disabled = true;
    els.lbRefAcceptedNext.disabled = true;
    syncReferencePreview();
    return;
  }
  const { hit, accepted } = context;
  const activeIndex = accepted.findIndex((attempt) => attempt.id === state.refPreviewAcceptedId);
  if (state.refPreviewAcceptedId && activeIndex < 0) state.refPreviewAcceptedId = null;
  els.lbRefAcceptedCount.textContent = String(accepted.length);
  els.lbRefAcceptedThumbs.innerHTML = accepted.map((attempt, index) => {
    const status = referenceAttemptStatus(attempt);
    const candidate = attempt.decision === "candidate";
    return (
      `<button type="button" class="ref-accepted-thumb${candidate ? " is-candidate" : ""}`
      + `${attempt.id === state.refPreviewAcceptedId ? " is-active" : ""}"`
      + ` data-accepted-id="${escapeAttr(attempt.id)}" data-accepted-index="${index}"`
      + ` title="${escapeAttr(`Preview ${attempt.version_label} (${status}) in the reference panel`)}">`
      + `<img src="${escapeAttr(attempt.thumb)}" alt="${escapeAttr(attempt.version_label)}" loading="lazy" draggable="false">`
      + `<span class="ref-accepted-tag${candidate ? " is-candidate" : ""}">${candidate ? "C" : "A"}</span>`
      + `</button>`
    );
  }).join("");
  const category = `${hit.pose.label} · ${hit.variant.label}`;
  els.lbRefAcceptedLabel.textContent = accepted.length
    ? (activeIndex >= 0
      ? `${category} · ${accepted[activeIndex].version_label}`
      : `${accepted.length} candidates/accepted · click to preview`)
    : `NO CANDIDATES OR ACCEPTED SHOTS IN ${category}`;
  els.lbRefAcceptedPrev.disabled = accepted.length < 2;
  els.lbRefAcceptedNext.disabled = accepted.length < 2;
  syncReferencePreview();
}

function cycleAccepted(delta) {
  const context = acceptedCategoryContext();
  if (!context || !context.accepted.length) return;
  const { accepted } = context;
  let index = accepted.findIndex((attempt) => attempt.id === state.refPreviewAcceptedId);
  if (index < 0) index = delta > 0 ? -1 : 0;
  const next = (index + delta + accepted.length) % accepted.length;
  previewAcceptedReference(accepted[next].id);
  renderAcceptedStrip();
}

function renderReferencePanel() {
  const refs = state.data?.references || [];
  state.references = refs;
  els.lbRefThumbs.replaceChildren();
  if (!refs.length) {
    state.refIndex = 0;
    state.refId = null;
  } else {
    const previousIndex = refs.findIndex((ref) => ref.id === state.refId);
    const index = previousIndex >= 0 ? previousIndex : Math.min(state.refIndex, refs.length - 1);
    state.refIndex = index;
    state.refId = refs[index].id;
    els.lbRefThumbs.innerHTML = refs.map((ref, thumbIndex) => {
      const boundLabels = referenceBindTitle(ref);
      const badges = (ref.variants || []).map(variantDisplay).join("·");
      const title = ref.label + (boundLabels ? ` — ${boundLabels}` : "");
      return `<button type="button" class="ref-thumb${thumbIndex === index ? " is-active" : ""}"`
        + ` data-ref-index="${thumbIndex}" title="${escapeAttr(title)}">`
        + `<img src="${escapeAttr(ref.url)}" alt="${escapeAttr(ref.label)}" loading="lazy" draggable="false">`
        + (badges ? `<span class="ref-bind">${escapeHtml(badges)}</span>` : "")
        + `</button>`;
    }).join("");
    els.lbRefEmpty.hidden = true;
  }
  renderAcceptedStrip();
}

function variantDisplay(key) {
  const definitions = state.data?.selected_variants || [];
  const index = definitions.findIndex((variant) => variant.key === key);
  return index >= 0 ? variantLetter(index) : String(key || "");
}

function referenceBindTitle(ref) {
  const definitions = state.data?.selected_variants || [];
  return (ref.variants || []).map((key) => {
    const definition = definitions.find((variant) => variant.key === key);
    return definition ? definition.label : key;
  }).join(", ");
}

function referenceMaxWidth() {
  let available = window.innerWidth;
  if (state.me.open) available = els.meMain?.clientWidth || available;
  else if (els.lightbox.open) available = els.lbStage.clientWidth || available;
  // Half the active screen: the drawer can grow until the reference is as
  // wide as the candidate viewport it is being compared against.
  return Math.max(REF_MIN_WIDTH + 60, Math.floor(available * 0.5));
}

function applyReferenceWidth(width, { persist = true } = {}) {
  const next = clamp(Math.round(Number(width) || REF_DEFAULT_WIDTH),
    REF_MIN_WIDTH, referenceMaxWidth());
  document.documentElement.style.setProperty("--ref-w", `${next}px`);
  state.refWidth = next;
  if (persist) {
    try { localStorage.setItem(STORAGE.refWidth, String(next)); } catch (_) { /* ignore */ }
  }
}

function referenceWasFitted() {
  if (state.me.open) {
    return state.me.loaded
      && Number.isFinite(state.me.scale)
      && Math.abs(state.me.scale - state.me.fitScale) <= Math.max(0.01, state.me.fitScale * 0.03);
  }
  return els.lbImage.classList.contains("is-ready")
    && Math.abs(state.lb.scale - state.lb.fitScale) <= Math.max(0.01, state.lb.fitScale * 0.03);
}

function onRefGripDown(event) {
  if (event.button !== 0 || !state.refPanelOpen) return;
  event.preventDefault();
  state.refResize = {
    startX: event.clientX,
    startWidth: els.lbRefPanel.getBoundingClientRect().width,
    wasFitted: referenceWasFitted(),
  };
  els.lbRefGrip.setPointerCapture?.(event.pointerId);
  els.lbRefGrip.classList.add("is-dragging");
  document.body.classList.add("is-resizing-ref");
}

function onRefGripMove(event) {
  const drag = state.refResize;
  if (!drag) return;
  event.preventDefault();
  applyReferenceWidth(drag.startWidth + (drag.startX - event.clientX), { persist: false });
}

function onRefGripUp() {
  const drag = state.refResize;
  if (!drag) return;
  state.refResize = null;
  els.lbRefGrip.classList.remove("is-dragging");
  document.body.classList.remove("is-resizing-ref");
  if (state.refWidth) {
    try { localStorage.setItem(STORAGE.refWidth, String(state.refWidth)); } catch (_) { /* ignore */ }
  }
  if (drag.wasFitted) {
    if (state.me.open) fitMe();
    else if (els.lightbox.open) fitView();
  }
}

function toggleReferencePanel(force) {
  const open = typeof force === "boolean" ? force : !state.refPanelOpen;
  state.refPanelOpen = open;
  els.lbRefPanel.hidden = !open;
  document.body.classList.toggle("ref-open", open);
  els.lbRefTab.setAttribute("aria-expanded", String(open));
  const glyph = $(".lb-ref-tab-glyph", els.lbRefTab);
  if (glyph) glyph.textContent = open ? "◂" : "▸";
  if (open) {
    state.refManual = false;
    if (state.refWidth) applyReferenceWidth(state.refWidth, { persist: false });
    renderReferencePanel();
    refreshReferenceContext();
  }
  updateReferenceHost();
  if (els.lightbox.open) setTimeout(fitView, 230);
  else if (state.me.open) setTimeout(fitMe, 230);
}

function initLightbox() {
  els.lbImage.addEventListener("load", onLightboxImageLoad);
  els.lbImage.addEventListener("error", onLightboxImageError);
  els.lbImage.addEventListener("dragstart", (event) => event.preventDefault());
  els.lbImage.addEventListener("contextmenu", (event) => {
    event.preventDefault();
    if (state.lb.id) openContextMenu(state.lb.id, event.clientX, event.clientY, els.lbImage);
  });

  els.lbViewport.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    state.lb.didPan = false;
    if (!els.lbImage.classList.contains("is-ready")) return;
    state.lb.drag = {
      startX: event.clientX, startY: event.clientY,
      originX: state.lb.x, originY: state.lb.y,
    };
    els.lbViewport.setPointerCapture?.(event.pointerId);
    els.lbViewport.classList.add("is-grabbing");
  });
  els.lbViewport.addEventListener("pointermove", (event) => {
    const drag = state.lb.drag;
    if (!drag) return;
    if (Math.abs(event.clientX - drag.startX) > 3
        || Math.abs(event.clientY - drag.startY) > 3) {
      state.lb.didPan = true;
    }
    state.lb.x = drag.originX + (event.clientX - drag.startX);
    state.lb.y = drag.originY + (event.clientY - drag.startY);
    applyLightboxTransform();
  });
  const endDrag = () => {
    if (!state.lb.drag) return;
    state.lb.drag = null;
    els.lbViewport.classList.remove("is-grabbing");
  };
  els.lbViewport.addEventListener("pointerup", endDrag);
  els.lbViewport.addEventListener("pointercancel", endDrag);
  els.lbViewport.addEventListener("dblclick", (event) => {
    if (event.target !== els.lbImage) return;
    event.preventDefault();
    toggleLightboxZoom();
  });
  // A plain click in the empty area around the candidate leaves the large view,
  // exactly like Escape. A click that ended a pan does not.
  els.lbViewport.addEventListener("click", (event) => {
    if (event.target !== els.lbViewport) return;
    if (state.lb.didPan) return;
    if (Date.now() < state.suppressClickUntil) return;
    closeLightbox();
  });
  els.lbViewport.addEventListener("wheel", (event) => {
    if (!els.lightbox.open) return;
    event.preventDefault();
    const rect = els.lbViewport.getBoundingClientRect();
    const anchorX = event.clientX - (rect.left + rect.width / 2);
    const anchorY = event.clientY - (rect.top + rect.height / 2);
    const factor = Math.exp(-event.deltaY * 0.0014);
    zoomLightbox(factor, anchorX, anchorY);
  }, { passive: false });

  els.lbKeep.addEventListener("click", () => setDecision(state.lb.id, "keep"));
  els.lbCandidate.addEventListener("click", () => setDecision(state.lb.id, "candidate"));
  els.lbFix.addEventListener("click", () => setDecision(state.lb.id, "fix"));
  els.lbBlooper.addEventListener("click", () => setDecision(state.lb.id, "blooper"));
  els.lbReject.addEventListener("click", () => setDecision(state.lb.id, "reject"));
  els.lbClear.addEventListener("click", () => setDecision(state.lb.id, null));
  els.lbPrev.addEventListener("click", () => navigateLightbox(-1));
  els.lbNext.addEventListener("click", () => navigateLightbox(1));
  els.lbClose.addEventListener("click", closeLightbox);
  els.lbFit.addEventListener("click", fitView);
  els.lbZoomIn.addEventListener("click", () => zoomLightbox(1.25));
  els.lbZoomOut.addEventListener("click", () => zoomLightbox(0.8));
  els.lbCopy.addEventListener("click", () => {
    const hit = state.lb.id ? findAttempt(state.lb.id) : null;
    if (hit) copyText(hit.attempt.path);
  });
  els.lbMask.addEventListener("click", () => {
    const id = state.lb.id;
    if (!id) return;
    closeLightbox();
    setTimeout(() => openMaskEditor(id), 40);
  });
  els.lbRefTab.addEventListener("click", () => toggleReferencePanel());
  els.lbRefClose.addEventListener("click", () => toggleReferencePanel(false));
  els.lbRefGrip.addEventListener("pointerdown", onRefGripDown);
  document.addEventListener("pointermove", onRefGripMove);
  document.addEventListener("pointerup", onRefGripUp);
  document.addEventListener("pointercancel", onRefGripUp);
  els.lbRefGrip.addEventListener("dblclick", (event) => {
    event.preventDefault();
    const wasFitted = referenceWasFitted();
    applyReferenceWidth(REF_DEFAULT_WIDTH);
    if (wasFitted) {
      if (state.me.open) fitMe();
      else if (els.lightbox.open) fitView();
    }
  });
  els.lbRefThumbs.addEventListener("click", (event) => {
    const button = event.target.closest("[data-ref-index]");
    if (button) setReference(Number(button.dataset.refIndex));
  });
  els.lbRefImage.addEventListener("error", () => {
    toast("Could not load the master reference", "error");
  });
  els.lbRefAcceptedPrev.addEventListener("click", () => cycleAccepted(-1));
  els.lbRefAcceptedNext.addEventListener("click", () => cycleAccepted(1));
  els.lbRefAcceptedThumbs.addEventListener("click", (event) => {
    const button = event.target.closest("[data-accepted-id]");
    if (!button) return;
    if (previewAcceptedReference(button.dataset.acceptedId)) renderAcceptedStrip();
  });

  els.lightbox.addEventListener("keydown", (event) => {
    const key = event.key;
    if (key === "Escape") return;
    if (key === "ArrowLeft" && event.shiftKey) {
      event.preventDefault();
      cycleAccepted(-1);
      return;
    }
    if (key === "ArrowRight" && event.shiftKey) {
      event.preventDefault();
      cycleAccepted(1);
      return;
    }
    if (key === "ArrowLeft") { event.preventDefault(); navigateLightbox(-1); return; }
    if (key === "ArrowRight") { event.preventDefault(); navigateLightbox(1); return; }
    if (key === "+" || key === "=") { event.preventDefault(); zoomLightbox(1.2); return; }
    if (key === "-" || key === "_") { event.preventDefault(); zoomLightbox(0.84); return; }
    if (key === "0") { event.preventDefault(); fitView(); return; }
    if (key.toLowerCase() === "a") { event.preventDefault(); setDecision(state.lb.id, "keep"); return; }
    if (key.toLowerCase() === "b") { event.preventDefault(); setDecision(state.lb.id, "blooper"); return; }
    if (key.toLowerCase() === "r") { event.preventDefault(); setDecision(state.lb.id, "reject"); return; }
    if (key.toLowerCase() === "f") { event.preventDefault(); setDecision(state.lb.id, "fix"); return; }
    if (key.toLowerCase() === "c") { event.preventDefault(); setDecision(state.lb.id, "candidate"); return; }
    if (key.toLowerCase() === "x") { event.preventDefault(); setDecision(state.lb.id, null); return; }
  });

  els.lightbox.addEventListener("click", (event) => {
    if (event.target === els.lightbox) closeLightbox();
  });
  els.lightbox.addEventListener("close", () => {
    closeContextMenu(false);
    state.refResize = null;
    els.lbRefGrip.classList.remove("is-dragging");
    document.body.classList.remove("is-resizing-ref");
    document.body.classList.remove("lightbox-open");
    els.lbImage.removeAttribute("src");
    els.lbImage.dataset.source = "";
    els.lbImage.classList.remove("is-ready");
    state.lb.nav = [];
    state.lb.id = null;
    state.lb.index = 0;
    state.lb.loadToken += 1;
    state.refPreviewAcceptedId = null;
    updateReferenceHost();
    if (state.refPanelOpen) refreshReferenceContext();
    else renderAcceptedStrip();
    syncHash(null);
    const origin = state.lb.openedFrom;
    state.lb.openedFrom = null;
    if (origin && document.contains(origin)) origin.focus({ preventScroll: true });
  });

  window.addEventListener("resize", () => {
    if (state.refWidth) applyReferenceWidth(state.refWidth, { persist: false });
    if (els.lightbox.open) fitView();
  });
}

function init() {
  els.density.value = String(state.density);
  applyDensity(false);
  applyTheme(state.theme, { remember: false });
  els.subtitle.textContent = "pose matrix · connecting";

  els.theme.addEventListener("change", () => applyTheme(els.theme.value));

  els.character.addEventListener("change", async () => {
    state.character = els.character.value || null;
    try { localStorage.setItem(STORAGE.character, state.character || ""); } catch (_) { /* ignore */ }
    await loadLibrary({ initial: true });
  });

  $$(".filter").forEach((button) => {
    button.addEventListener("click", () => setFilter(button.dataset.filter));
  });
  $$(".stat[data-stat-filter]").forEach((button) => {
    button.addEventListener("click", () => {
      const value = button.dataset.statFilter;
      setFilter(state.filter === value ? "all" : value);
    });
  });
  els.showRejected.addEventListener("click", () => {
    state.showRejected = !state.showRejected;
    if (!state.showRejected && state.filter === "reject") state.filter = "all";
    try {
      localStorage.setItem(STORAGE.showRejected, state.showRejected ? "1" : "0");
      localStorage.setItem(STORAGE.filter, state.filter);
    } catch (_) { /* ignore */ }
    updateShowRejectedUI();
    applyFilter();
  });
  els.density.addEventListener("input", () => applyDensity());
  els.refresh.addEventListener("click", refreshLibrary);
  els.export.addEventListener("click", () => {
    if (!state.data) return;
    if (!state.data.totals.kept) {
      toast("Nothing accepted yet — right-click a shot and choose Accept", "error");
      return;
    }
    const url = `/api/export?character=${encodeURIComponent(state.data.selected || "")}&format=json`;
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    toast(`Exporting ${state.data.totals.kept} accepted path(s)`, "keep");
  });
  els.help.addEventListener("click", openHelp);
  els.helpClose.addEventListener("click", () => els.helpDialog.close());
  els.helpDialog.addEventListener("click", (event) => {
    if (event.target === els.helpDialog) els.helpDialog.close();
  });
  els.helpReset.addEventListener("click", resetLayout);
  els.variantReset.addEventListener("click", resetLayout);
  els.variantTabList.addEventListener("click", (event) => {
    const button = event.target.closest("[data-variant-tab]");
    if (button) toggleVariantVisibility(button.dataset.variantTab);
  });

  els.warningToggle.addEventListener("click", () => {
    state.warningOpen = !state.warningOpen;
    els.warningBody.hidden = !state.warningOpen;
    els.warningToggle.setAttribute("aria-expanded", String(state.warningOpen));
  });

  els.grid.addEventListener("click", handleGridClick);
  els.grid.addEventListener("keydown", handleGridKeydown);
  els.grid.addEventListener("contextmenu", (event) => {
    const attempt = event.target.closest(".attempt");
    if (!attempt || !attempt.dataset.id) return;
    event.preventDefault();
    openContextMenu(attempt.dataset.id, event.clientX, event.clientY, attempt);
  });
  els.grid.addEventListener("pointerover", (event) => {
    const card = event.target.closest(".attempt");
    if (!card || card.dataset.id === state.hoveredId) return;
    $$(".attempt.is-hovered", els.grid).forEach((item) => item.classList.remove("is-hovered"));
    state.hoveredId = card.dataset.id;
    state.refCardId = card.dataset.id;
    card.classList.add("is-hovered");
    if (state.refPanelOpen) refreshReferenceContext();
  });
  els.grid.addEventListener("pointerout", (event) => {
    const card = event.target.closest(".attempt");
    if (!card) return;
    if (event.relatedTarget instanceof Node && card.contains(event.relatedTarget)) return;
    card.classList.remove("is-hovered");
    if (state.hoveredId === card.dataset.id) state.hoveredId = null;
  });
  els.grid.addEventListener("dragstart", (event) => {
    const card = event.target.closest(".attempt");
    if (!card) return;
    const hit = findAttempt(card.dataset.id);
    if (!hit) return;
    state.dragId = card.dataset.id;
    state.hoveredId = card.dataset.id;
    event.dataTransfer?.setData("text/plain", card.dataset.id);
    if (event.dataTransfer) event.dataTransfer.effectAllowed = "move";
    card.classList.add("is-drag-source");
    document.body.classList.add("is-dragging-card");
    closeContextMenu(false);
  });
  els.grid.addEventListener("dragend", () => cleanupCardDrag());
  els.grid.addEventListener("dragover", (event) => {
    const leaf = event.target.closest(".leaf");
    if (!leaf || !state.dragId || state.solo) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
    $$(".leaf.is-drop-target", els.grid).forEach((item) => {
      if (item !== leaf) item.classList.remove("is-drop-target");
    });
    leaf.classList.add("is-drop-target");
  });
  els.grid.addEventListener("dragleave", (event) => {
    const leaf = event.target.closest(".leaf");
    if (!leaf) return;
    if (event.relatedTarget instanceof Node && leaf.contains(event.relatedTarget)) return;
    leaf.classList.remove("is-drop-target");
  });
  els.grid.addEventListener("drop", (event) => {
    const leaf = event.target.closest(".leaf");
    if (!leaf || !state.dragId) return;
    event.preventDefault();
    const id = state.dragId;
    const row = leaf.closest(".pose-row");
    const poseKey = row?.dataset.poseKey;
    const variantKey = leaf.dataset.variantKey;
    cleanupCardDrag();
    if (poseKey && variantKey) moveAttemptTo(id, poseKey, variantKey);
  });
  els.grid.addEventListener("scroll", (event) => {
    if (event.target.classList?.contains("filmstrip")) updateScrollButtons(event.target);
  }, true);
  els.grid.addEventListener("error", (event) => {
    const image = event.target;
    if (!(image instanceof HTMLImageElement) || !image.classList.contains("thumb")) return;
    image.classList.add("is-broken");
    image.closest(".attempt")?.classList.add("is-broken");
  }, true);
  els.grid.addEventListener("wheel", (event) => {
    const strip = event.target.closest(".filmstrip");
    if (!strip) return;
    if (strip.scrollWidth <= strip.clientWidth) return;
    const horizontal = Math.abs(event.deltaX) > Math.abs(event.deltaY);
    // Do not steal normal vertical page scrolling. Shift+wheel and trackpad
    // horizontal gestures browse versions; the scrollbar/chevrons also work.
    if (!event.shiftKey && !horizontal) return;
    event.preventDefault();
    strip.scrollLeft += event.shiftKey && !horizontal ? event.deltaY : event.deltaX;
  }, { passive: false });
  els.grid.addEventListener("pointerdown", onRailDown);
  els.grid.addEventListener("dblclick", (event) => {
    const rail = event.target.closest(".leaf-rail");
    if (rail) {
      event.preventDefault();
      toggleMinimized(rail.closest(".leaf").dataset.variantKey);
      return;
    }
  });
  document.addEventListener("pointermove", onRailMove);
  document.addEventListener("pointerup", onRailUp);
  document.addEventListener("pointercancel", onRailUp);

  els.contextMenu.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");
    if (!button || button.disabled) return;
    runContextAction(button.dataset.action);
  });
  document.addEventListener("pointerdown", (event) => {
    if (els.contextMenu.hidden) return;
    if (!els.contextMenu.contains(event.target)) {
      closeContextMenu(false);
      // Dismissing the menu should not also close the large view or open a card.
      state.suppressClickUntil = Date.now() + 150;
    }
  }, true);
  document.addEventListener("keydown", (event) => {
    if (els.contextMenu.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      closeContextMenu();
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const buttons = $$("button:not(:disabled)", els.contextMenu);
      if (!buttons.length) return;
      const index = buttons.indexOf(document.activeElement);
      const next = event.key === "ArrowDown"
        ? (index + 1 + buttons.length) % buttons.length
        : (index - 1 + buttons.length) % buttons.length;
      buttons[next].focus();
      return;
    }
    if (event.key.toLowerCase() === "a") { event.preventDefault(); runContextAction("keep"); }
    else if (event.key.toLowerCase() === "b") { event.preventDefault(); runContextAction("blooper"); }
    else if (event.key.toLowerCase() === "r") { event.preventDefault(); runContextAction("reject"); }
    else if (event.key.toLowerCase() === "f") { event.preventDefault(); runContextAction("fix"); }
    else if (event.key.toLowerCase() === "c") { event.preventDefault(); runContextAction("candidate"); }
    else if (event.key.toLowerCase() === "x") { event.preventDefault(); runContextAction("clear"); }
  });

  document.addEventListener("keydown", (event) => {
    if (event.defaultPrevented || event.repeat) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (!els.contextMenu.hidden || els.lightbox.open || els.helpDialog.open
        || els.maskEditor.open) return;
    const target = event.target;
    if (target instanceof Element
        && target.closest("input, select, textarea, [contenteditable='true']")) return;
    if (state.refPanelOpen && event.shiftKey
        && (event.key === "ArrowLeft" || event.key === "ArrowRight")) {
      event.preventDefault();
      cycleAccepted(event.key === "ArrowLeft" ? -1 : 1);
      return;
    }
    const hoveredCard = document.querySelector(".attempt:hover");
    const hoveredId = hoveredCard?.dataset.id || state.hoveredId;
    if (!hoveredId) return;
    const key = event.key.toLowerCase();
    const hit = findAttempt(hoveredId);
    if (!hit) return;
    if (key in DECISION_KEYS) {
      event.preventDefault();
      setDecision(hoveredId, DECISION_KEYS[key]);
      return;
    }
  });

  window.addEventListener("hashchange", () => {
    const match = location.hash.match(/^#img=([0-9a-f]{12,40})$/i);
    if (!match) {
      if (els.lightbox.open) closeLightbox();
      return;
    }
    if (match[1] !== state.lb.id) openFromHash();
  });
  window.addEventListener("focus", () => {
    if (state.lastLoaded && Date.now() - state.lastLoaded > 60_000 && !state.fetching) {
      loadLibrary({ quiet: true });
    }
  });
  window.addEventListener("blur", dismissNativeTooltips);
  window.addEventListener("focus", restoreNativeTooltips);
  document.addEventListener("keydown", onDecisionUndoKeydown);

  initLightbox();
  initMaskEditor();
  updateReferenceHost();
  loadLibrary({ initial: true });
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", init, { once: true });
} else {
  init();
}
