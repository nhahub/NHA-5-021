/**
 * NVIP Imagery Visual Intelligence Explorer & Annotation System (F3, F4, F5)
 * Pure vanilla JavaScript - no external framework, fully local & offline.
 */
(function () {
  "use strict";

  // Data injected from backend builder
  const DATA = window.__NVIP_DATA__ || {};
  const MANIFEST = DATA.manifest || { records: [] };
  const REPORT = DATA.report || { pairs: [] };
  const SAMPLES = DATA.sample_annotations || [];

  const IMAGE_WIDTH = 1200;
  const IMAGE_HEIGHT = 900;
  const STORAGE_KEY = "nvip_annotations_store_v1";

  // Application State
  const state = {
    currentPairIndex: 0,
    mode: "side-by-side", // "side-by-side" | "swipe" | "overlay" | "difference"
    tool: "pan", // "pan" | "draw_rect" | "draw_poly"
    zoom: 1.0,
    panX: 0,
    panY: 0,
    isPanning: false,
    dragStartX: 0,
    dragStartY: 0,
    swipePct: 50,
    opacityPct: 50,
    annotations: [],
    selectedAnnotationId: null,
    activeDrawingTargetRole: "image-a", // "image-a" | "image-b" | "combined"
    currentActorId: "analyst-hassan",
    lastFocusedElement: null,
    // Drawing states
    drawingRect: null, // { startX, startY, curX, curY }
    drawingPoly: [], // [ [x, y], ... ]
  };

  // DOM Elements cache
  let dom = {};

  function init() {
    cacheDom();
    loadAnnotations();
    setupEventListeners();
    updatePairSelection(0);
    renderAnnotationsList();
    fitToContainer();
    checkBackendSync();
  }

  function cacheDom() {
    dom = {
      pairSelect: document.getElementById("pair-select"),
      modeBtns: document.querySelectorAll("[data-mode]"),
      toolBtns: document.querySelectorAll("[data-tool]"),
      zoomInBtn: document.getElementById("zoom-in-btn"),
      zoomOutBtn: document.getElementById("zoom-out-btn"),
      zoomResetBtn: document.getElementById("zoom-reset-btn"),
      zoomFitBtn: document.getElementById("zoom-fit-btn"),
      zoomLevelDisplay: document.getElementById("zoom-level-display"),
      exportBtn: document.getElementById("export-annotations-btn"),
      importBtn: document.getElementById("import-annotations-btn"),
      importFileInput: document.getElementById("import-file-input"),
      resetSamplesBtn: document.getElementById("reset-samples-btn"),

      // Workspaces
      viewportContainer: document.getElementById("viewport-container"),
      sideBySideWrap: document.getElementById("side-by-side-wrap"),
      swipeWrap: document.getElementById("swipe-wrap"),
      overlayWrap: document.getElementById("overlay-wrap"),
      diffWrap: document.getElementById("diff-wrap"),

      // Images & Contents
      imgAEls: document.querySelectorAll(".img-target-a"),
      imgBEls: document.querySelectorAll(".img-target-b"),
      contentTransforms: document.querySelectorAll(".viewport-content"),

      // Swipe
      swipeDivider: document.getElementById("swipe-divider"),
      swipeLayerB: document.getElementById("swipe-layer-b"),
      swipeRangeInput: document.getElementById("swipe-range-input"),
      swipeRangeContainer: document.getElementById("swipe-range-container"),

      // Overlay
      overlayLayerB: document.getElementById("overlay-layer-b"),
      opacityRangeInput: document.getElementById("opacity-range-input"),
      opacityRangeContainer: document.getElementById("opacity-range-container"),

      // Notice Banners
      julyWarningBanner: document.getElementById("july-warning-banner"),
      pairRejectionBanner: document.getElementById("pair-rejection-banner"),
      pairRejectionReason: document.getElementById("pair-rejection-reason"),

      // SVGs
      svgOverlays: document.querySelectorAll(".annotation-svg-overlay"),

      // Sidebar
      tabBtns: document.querySelectorAll(".sidebar-tab-btn"),
      tabPanes: document.querySelectorAll(".sidebar-pane"),
      annotationList: document.getElementById("annotation-list"),
      annSearchInput: document.getElementById("annotation-search-input"),
      diagTableBody: document.getElementById("diag-table-body"),
      diffMetricsContainer: document.getElementById("diff-metrics-container"),
      diffCandidateList: document.getElementById("diff-candidate-list"),
      metaRecordA: document.getElementById("meta-record-a"),
      metaRecordB: document.getElementById("meta-record-b"),
      pairStatusBadge: document.getElementById("pair-status-badge"),

      // Modal
      annotationModal: document.getElementById("annotation-modal"),
      modalTitle: document.getElementById("modal-title"),
      annTargetSelect: document.getElementById("ann-target-select"),
      annLabelInput: document.getElementById("ann-label-input"),
      annCategorySelect: document.getElementById("ann-category-select"),
      annNoteInput: document.getElementById("ann-note-input"),
      annCoordsInput: document.getElementById("ann-coords-input"),
      annCoordsDisplay: document.getElementById("ann-coords-display"),
      modalSaveBtn: document.getElementById("modal-save-btn"),
      modalCancelBtn: document.getElementById("modal-cancel-btn"),
      modalDeleteBtn: document.getElementById("modal-delete-btn"),
    };
  }

  // --- Annotations Persistence ---
  function loadAnnotations() {
    try {
      const stored = localStorage.getItem(STORAGE_KEY);
      if (stored !== null) {
        let parsed;
        try {
          parsed = JSON.parse(stored);
        } catch (jsonErr) {
          console.warn("Corrupt JSON in annotations localStorage; quarantining backup", jsonErr);
          try {
            localStorage.setItem(`${STORAGE_KEY}_corrupt_backup`, stored);
          } catch (_) {}
          parsed = null;
        }

        if (Array.isArray(parsed)) {
          const valid = [];
          const corrupt = [];
          const seenIds = new Set();
          for (const item of parsed) {
            const errs = validateAnnotationClient(item);
            if (errs.length === 0 && item && item.annotation_id && !seenIds.has(item.annotation_id)) {
              seenIds.add(item.annotation_id);
              valid.push(item);
            } else {
              corrupt.push({ item, errors: errs });
            }
          }
          if (corrupt.length > 0) {
            console.warn(`Quarantining ${corrupt.length} corrupt annotation records from localStorage`, corrupt);
            try {
              localStorage.setItem(`${STORAGE_KEY}_corrupt_backup`, JSON.stringify(corrupt));
            } catch (_) {}
          }
          state.annotations = valid;
          return;
        }
      }
    } catch (e) {
      console.warn("Could not read local storage annotations, loading samples", e);
    }
    // Fallback to reference sample annotations only on first session (stored === null)
    state.annotations = JSON.parse(JSON.stringify(SAMPLES));
    saveAnnotationsToStorage();
  }

  async function checkBackendSync() {
    if (window.location && window.location.protocol && window.location.protocol.startsWith("http")) {
      try {
        const resp = await fetch("/api/v1/annotations", {
          headers: { "X-Actor-Id": (typeof state !== "undefined" && state.currentActorId) ? state.currentActorId : "analyst-hassan" }
        });
        if (resp.ok) {
          const data = await resp.json();
          if (data && Array.isArray(data.annotations)) {
            state.apiAvailable = true;
            state.annotations = data.annotations;
            saveAnnotationsToStorage();
            renderAnnotationsList();
            renderSvgAnnotations();
          }
        }
      } catch (err) {
        console.info("REST API backend not reachable, using localStorage", err);
      }
    }
  }

  function saveAnnotationsToStorage() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.annotations));
    } catch (e) {
      console.error("Failed to save annotations to localStorage", e);
      alert("Storage Warning: Unable to save annotations to browser localStorage (quota exceeded or storage restricted). Please use 'Export JSON' to save your work.");
    }
  }

  async function syncAnnotationToBackend(ann, action = "upsert") {
    if (!window.location || !window.location.protocol || !window.location.protocol.startsWith("http")) {
      return { ok: true, httpAvailable: false };
    }
    const actorId = (typeof state !== "undefined" && state.currentActorId) ? state.currentActorId : "analyst-hassan";
    try {
      if (action === "delete") {
        const resp = await fetch(`/api/v1/annotations/${encodeURIComponent(ann.annotation_id)}`, {
          method: "DELETE",
          headers: { "X-Actor-Id": actorId }
        });
        if (!resp.ok) {
          const errBody = await resp.json().catch(() => ({}));
          console.warn("Backend rejected annotation deletion:", resp.status, errBody);
          return { ok: false, status: resp.status, error: errBody, httpAvailable: true };
        }
        return { ok: true, status: resp.status, httpAvailable: true };
      } else {
        const isUpdate = action === "update" || (action === "upsert" && ann.version > 1 && !ann._isNew);
        const method = isUpdate ? "PUT" : "POST";
        const url = isUpdate
          ? `/api/v1/annotations/${encodeURIComponent(ann.annotation_id)}`
          : "/api/v1/annotations";
        const resp = await fetch(url, {
          method,
          headers: { "Content-Type": "application/json", "X-Actor-Id": actorId },
          body: JSON.stringify(ann),
        });
        if (!resp.ok) {
          const errBody = await resp.json().catch(() => ({}));
          console.warn("Backend rejected annotation sync:", resp.status, errBody);
          return { ok: false, status: resp.status, error: errBody, httpAvailable: true };
        }
        const data = await resp.json().catch(() => null);
        return { ok: true, status: resp.status, data: data, httpAvailable: true };
      }
    } catch (err) {
      console.warn("Backend API sync failed:", err);
      return { ok: false, status: 0, error: { error: err.message }, httpAvailable: true };
    }
  }

  // --- Event Listeners Setup ---
  function setupEventListeners() {
    // Pair selection change
    dom.pairSelect.addEventListener("change", (e) => {
      updatePairSelection(parseInt(e.target.value, 10));
    });

    // Mode tabs
    dom.modeBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        setComparisonMode(btn.dataset.mode);
      });
    });

    // Tool buttons (Pan, Draw Rect, Draw Poly)
    dom.toolBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        setTool(btn.dataset.tool);
      });
    });

    // Zoom buttons
    dom.zoomInBtn.addEventListener("click", () => zoomStep(1.25));
    dom.zoomOutBtn.addEventListener("click", () => zoomStep(0.8));
    dom.zoomResetBtn.addEventListener("click", () => {
      state.zoom = 1.0;
      centerImage();
    });
    dom.zoomFitBtn.addEventListener("click", fitToContainer);

    // Sidebar tabs
    dom.tabBtns.forEach((btn) => {
      btn.addEventListener("click", () => {
        dom.tabBtns.forEach((b) => b.classList.remove("active"));
        dom.tabPanes.forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        const pane = document.getElementById(btn.dataset.tab);
        if (pane) pane.classList.add("active");
      });
    });

    // Swipe Slider & Divider Drag
    if (dom.swipeRangeInput) {
      dom.swipeRangeInput.addEventListener("input", (e) => {
        setSwipePct(parseFloat(e.target.value));
      });
    }
    setupSwipeDividerDrag();

    // Opacity Slider
    if (dom.opacityRangeInput) {
      dom.opacityRangeInput.addEventListener("input", (e) => {
        setOpacityPct(parseFloat(e.target.value));
      });
    }

    // Viewport Panning & Drawing Interactions
    setupViewportInteractions();

    // Export & Import
    dom.exportBtn.addEventListener("click", exportAnnotations);
    dom.importBtn.addEventListener("click", () => dom.importFileInput.click());
    dom.importFileInput.addEventListener("change", handleImportFile);
    dom.resetSamplesBtn.addEventListener("click", resetSampleAnnotations);
    if (dom.annSearchInput) {
      dom.annSearchInput.addEventListener("input", renderAnnotationsList);
    }

    // Modal Events
    dom.modalSaveBtn.addEventListener("click", saveModalAnnotation);
    dom.modalCancelBtn.addEventListener("click", closeModal);
    dom.modalDeleteBtn.addEventListener("click", deleteCurrentModalAnnotation);

    // Modal Focus Trapping (Tab / Shift+Tab cycling inside dialog)
    if (dom.annotationModal) {
      dom.annotationModal.addEventListener("keydown", (e) => {
        if (e.key === "Tab") {
          const focusableEls = dom.annotationModal.querySelectorAll(
            'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
          );
          const visibleFocusables = Array.from(focusableEls).filter(
            (el) => el.offsetParent !== null && window.getComputedStyle(el).display !== "none"
          );
          if (visibleFocusables.length === 0) return;
          const firstEl = visibleFocusables[0];
          const lastEl = visibleFocusables[visibleFocusables.length - 1];

          if (e.shiftKey) {
            if (document.activeElement === firstEl) {
              e.preventDefault();
              lastEl.focus();
            }
          } else {
            if (document.activeElement === lastEl) {
              e.preventDefault();
              firstEl.focus();
            }
          }
        }
      });
    }

    // Keyboard shortcuts
    window.addEventListener("keydown", handleGlobalKeyDown);
    window.addEventListener("resize", () => {
      // Keep within bounds on window resize
      applyTransform();
    });
  }

  // --- Pair Selection & Image Updates ---
  function updatePairSelection(index) {
    if (!REPORT.pairs || !REPORT.pairs[index]) return;
    state.currentPairIndex = index;
    const pair = REPORT.pairs[index];

    // Find records in manifest
    const recordA = MANIFEST.records.find((r) => r.asset_id === pair.image_a_id) || {};
    const recordB = MANIFEST.records.find((r) => r.asset_id === pair.image_b_id) || {};

    // Update images src
    const srcA = recordA.local_filename
      ? `../../../data/Imagery_Data/bronze/raw/hg-01/${recordA.local_filename}`
      : "";
    const srcB = recordB.local_filename
      ? `../../../data/Imagery_Data/bronze/raw/hg-01/${recordB.local_filename}`
      : "";

    dom.imgAEls.forEach((el) => { el.src = srcA; });
    dom.imgBEls.forEach((el) => { el.src = srcB; });

    // Update labels in viewports
    const labelA = `${recordA.visualization_date || "Image A"} (Terra/MODIS)`;
    const labelB = `${recordB.visualization_date || "Image B"} (Terra/MODIS)`;
    const badgeA = document.getElementById("label-badge-a");
    const badgeB = document.getElementById("label-badge-b");
    if (badgeA) badgeA.textContent = labelA;
    if (badgeB) badgeB.textContent = labelB;

    // Check pair status: rejected, flagged July, or candidate prototype
    const isRejected = pair.status === "rejected" || pair.requested_grid_compatible === false || (pair.rejection_reasons && pair.rejection_reasons.length > 0);
    const involvesJuly = (pair.dates || []).some((d) => d && d.startsWith("2024-07"));

    if (isRejected) {
      if (dom.pairRejectionBanner) {
        dom.pairRejectionBanner.style.display = "flex";
        if (dom.pairRejectionReason) {
          dom.pairRejectionReason.textContent = (pair.rejection_reasons || ["Incompatible pair grid or projection"]).join("; ");
        }
      }
      if (dom.julyWarningBanner) dom.julyWarningBanner.style.display = "none";
      dom.pairStatusBadge.textContent = "Rejected: Incompatible";
      dom.pairStatusBadge.className = "badge badge-warning";
    } else if (involvesJuly) {
      if (dom.pairRejectionBanner) dom.pairRejectionBanner.style.display = "none";
      if (dom.julyWarningBanner) dom.julyWarningBanner.style.display = "flex";
      dom.pairStatusBadge.textContent = "Flagged: July Artifacts";
      dom.pairStatusBadge.className = "badge badge-warning";
    } else {
      if (dom.pairRejectionBanner) dom.pairRejectionBanner.style.display = "none";
      if (dom.julyWarningBanner) dom.julyWarningBanner.style.display = "none";
      dom.pairStatusBadge.textContent = "Candidate Prototype";
      dom.pairStatusBadge.className = "badge badge-candidate";
    }

    // Populate Sidebar Metadata
    populateMetadata(recordA, recordB, pair);
    populateDiagnostics(pair);
    populateDifferenceBaseline(pair);
    renderSvgAnnotations();
  }

  function populateMetadata(recordA, recordB, pair) {
    dom.metaRecordA.innerHTML = renderMetaTable(recordA);
    dom.metaRecordB.innerHTML = renderMetaTable(recordB);
  }

  function renderMetaTable(rec) {
    if (!rec.asset_id) return "<p>Record not found</p>";
    return `
      <dl class="meta-grid">
        <dt>Date Label:</dt><dd><strong>${escapeHtml(rec.visualization_date)}</strong></dd>
        <dt>Capture Time:</dt><dd><code>null</code> (daily visualization)</dd>
        <dt>Mission/Sensor:</dt><dd>${escapeHtml(rec.mission || "")} / ${escapeHtml(rec.instrument || "")}</dd>
        <dt>Dimensions:</dt><dd>${rec.inspection ? rec.inspection.width + " x " + rec.inspection.height : "1200 x 900"} px</dd>
        <dt>CRS / Extent:</dt><dd>${escapeHtml(rec.spatial_footprint ? rec.spatial_footprint.crs : "EPSG:4326")}</dd>
        <dt>Grid Spacing:</dt><dd>1/300&deg; per pixel</dd>
        <dt>Original Hash:</dt><dd><code style="font-size:11px">${(rec.raw_sha256 || "").slice(0, 16)}...</code></dd>
        <dt>Source Request:</dt><dd><a href="${escapeHtml(rec.source_url)}" target="_blank" rel="noopener">NASA GIBS WMS</a></dd>
      </dl>
    `;
  }

  function populateDiagnostics(pair) {
    const isRejected = pair.status === "rejected" || pair.requested_grid_compatible === false;
    const diag = pair.global_diagnostic || {};
    const patches = pair.patches || [];

    const globalShiftDisplay = isRejected
      ? "N/A (rejected)"
      : (Array.isArray(diag.shift_yx_pixels) ? JSON.stringify(diag.shift_yx_pixels) : "N/A (unaligned)");

    const globalNccDisplay = (isRejected || diag.edge_ncc_after == null)
      ? "N/A"
      : diag.edge_ncc_after.toFixed(3);

    const globalStatusBadge = isRejected
      ? '<span class="badge badge-warning">Rejected</span>'
      : (diag.supported ? '<span class="badge badge-candidate">Supported</span>' : '<span class="badge badge-warning">Flagged</span>');

    let rowsHtml = `
      <tr>
        <td><strong>Whole Image</strong></td>
        <td><code>${escapeHtml(globalShiftDisplay)}</code></td>
        <td>${escapeHtml(globalNccDisplay)}</td>
        <td>${globalStatusBadge}</td>
      </tr>
    `;

    patches.forEach((p, idx) => {
      const rect = p.rectangle_xywh || [];
      const patchShift = (Array.isArray(p.shift_yx_pixels)) ? JSON.stringify(p.shift_yx_pixels) : "N/A";
      const patchNcc = (isRejected || p.edge_ncc_after == null) ? "N/A" : p.edge_ncc_after.toFixed(3);
      const patchStatus = isRejected
        ? '<span class="badge badge-warning">N/A</span>'
        : (p.supported ? '<span class="badge badge-candidate">Pass</span>' : '<span class="badge badge-warning">Fail</span>');

      rowsHtml += `
        <tr>
          <td>Patch ${idx + 1} (${rect[0]},${rect[1]})</td>
          <td><code>${escapeHtml(patchShift)}</code></td>
          <td>${escapeHtml(patchNcc)}</td>
          <td>${patchStatus}</td>
        </tr>
      `;
    });

    dom.diagTableBody.innerHTML = rowsHtml;
  }

  function populateDifferenceBaseline(pair) {
    const diff = pair.exploratory_difference_baseline;
    if (!dom.diffMetricsContainer || !dom.diffCandidateList) return;

    if (!diff || !diff.metrics) {
      dom.diffMetricsContainer.innerHTML = "<p style='color:var(--text-muted);margin:0;'>No difference baseline metrics computed for this pair.</p>";
      dom.diffCandidateList.innerHTML = "<p style='color:var(--text-muted);font-size:12px;text-align:center;'>No candidate change regions.</p>";
      return;
    }

    const m = diff.metrics;
    dom.diffMetricsContainer.innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px 12px;">
        <div>Mean &Delta;: <strong>${m.mean_absolute_difference.toFixed(2)}</strong> / 255</div>
        <div>Max &Delta;: <strong>${m.max_absolute_difference.toFixed(1)}</strong></div>
        <div>Active Pixels: <strong>${m.pixels_exceeding_threshold.toLocaleString()}</strong> (${(m.fraction_exceeding_threshold * 100).toFixed(2)}%)</div>
        <div>Candidates: <strong>${diff.candidate_region_count}</strong> regions</div>
      </div>
    `;

    const candidates = diff.candidate_regions || [];
    if (candidates.length === 0) {
      dom.diffCandidateList.innerHTML = "<p style='color:var(--text-muted);font-size:12px;text-align:center;'>No candidate change regions exceeding screening thresholds.</p>";
      return;
    }

    let html = "";
    candidates.forEach((cand, idx) => {
      const rect = cand.rectangle_xywh;
      html += `
        <div class="annotation-item" data-cand-idx="${idx}">
          <div class="annotation-item-header">
            <span class="annotation-title">${cand.candidate_id}: ${escapeHtml(cand.tentative_category)}</span>
            <span class="badge badge-warning">Mean &Delta;: ${cand.mean_absolute_difference.toFixed(1)}</span>
          </div>
          <div class="annotation-note">${escapeHtml(cand.screening_note)}</div>
          <div class="annotation-meta-line">
            <span>Box: [${rect.join(", ")}] &middot; Area: ${cand.active_pixel_count} px</span>
            <button class="annotate-cand-btn btn-primary" data-cand-idx="${idx}" title="Promote to F5 annotation" style="font-size:11px;min-height:24px;padding:2px 8px;">
              Annotate
            </button>
          </div>
        </div>
      `;
    });

    dom.diffCandidateList.innerHTML = html;

    // Attach click events to candidate items and "Annotate" buttons
    dom.diffCandidateList.querySelectorAll(".annotate-cand-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const cand = candidates[parseInt(btn.dataset.candIdx, 10)];
        if (cand) {
          const pair = (REPORT.pairs && REPORT.pairs[state.currentPairIndex]) || {};
          const pairId = pair.pair_id || (pair.dates ? pair.dates.join("_") : "unknown");
          openCreateModal("rectangle", cand.rectangle_xywh, {
            label: `Candidate: ${cand.candidate_id} (${cand.tentative_category})`,
            category: cand.tentative_category,
            note: `${cand.screening_note} (Mean Delta: ${cand.mean_absolute_difference.toFixed(1)}, Peak: ${cand.peak_absolute_difference.toFixed(1)})`,
            evidence_links: [
              "method:hg01-photometric-difference-baseline-v1",
              `candidate:${cand.candidate_id}`,
              `pair:${pairId}`,
              `output/hassan-imagery/review/analysis/analysis_${pairId}.json`,
            ],
          });
        }
      });
    });

    dom.diffCandidateList.querySelectorAll(".annotation-item").forEach((item) => {
      item.addEventListener("click", () => {
        const cand = candidates[parseInt(item.dataset.candIdx, 10)];
        if (cand) {
          const rect = cand.rectangle_xywh;
          const cx = rect[0] + rect[2] / 2;
          const cy = rect[1] + rect[3] / 2;
          const containerRect = dom.viewportContainer.getBoundingClientRect();
          const panelWidth = state.mode === "side-by-side" ? containerRect.width / 2 : containerRect.width;
          state.panX = panelWidth / 2 - cx * state.zoom;
          state.panY = containerRect.height / 2 - cy * state.zoom;
          applyTransform();
        }
      });
    });
  }

  // --- Comparison Mode Switching ---
  function setComparisonMode(mode) {
    state.mode = mode;
    dom.modeBtns.forEach((btn) => {
      btn.classList.toggle("btn-active", btn.dataset.mode === mode);
      btn.setAttribute("aria-selected", btn.dataset.mode === mode);
    });

    dom.sideBySideWrap.style.display = mode === "side-by-side" ? "grid" : "none";
    dom.swipeWrap.style.display = mode === "swipe" ? "block" : "none";
    dom.overlayWrap.style.display = mode === "overlay" ? "block" : "none";
    dom.diffWrap.style.display = mode === "difference" ? "block" : "none";

    dom.swipeRangeContainer.style.display = mode === "swipe" ? "inline-flex" : "none";
    dom.opacityRangeContainer.style.display = mode === "overlay" ? "inline-flex" : "none";

    renderSvgAnnotations();
    applyTransform();
  }

  // --- Tool Switching ---
  function setTool(tool) {
    state.tool = tool;
    dom.toolBtns.forEach((btn) => {
      btn.classList.toggle("btn-active", btn.dataset.tool === tool);
    });
    dom.viewportContainer.classList.toggle("mode-drawing", tool !== "pan");
    // Clear in-progress polygon if user switched away
    if (tool !== "draw_poly") {
      state.drawingPoly = [];
      clearTempDraw();
    }
  }

  // --- Zoom & Pan Transforms ---
  function zoomStep(factor) {
    const newZoom = Math.max(0.5, Math.min(8.0, state.zoom * factor));
    // Center-focused zoom
    const containerRect = dom.viewportContainer.getBoundingClientRect();
    const cx = containerRect.width / 2;
    const cy = containerRect.height / 2;
    state.panX = cx - (cx - state.panX) * (newZoom / state.zoom);
    state.panY = cy - (cy - state.panY) * (newZoom / state.zoom);
    state.zoom = newZoom;
    applyTransform();
  }

  function centerImage() {
    const rect = dom.viewportContainer.getBoundingClientRect();
    // In side-by-side, each panel is half-width
    const panelWidth = state.mode === "side-by-side" ? rect.width / 2 : rect.width;
    state.panX = (panelWidth - IMAGE_WIDTH * state.zoom) / 2;
    state.panY = (rect.height - IMAGE_HEIGHT * state.zoom) / 2;
    applyTransform();
  }

  function fitToContainer() {
    const rect = dom.viewportContainer.getBoundingClientRect();
    const isNarrow = rect.width <= 768;
    const isStackedSideBySide = state.mode === "side-by-side" && isNarrow;
    const targetW = (state.mode === "side-by-side" && !isNarrow) ? rect.width / 2 - 16 : rect.width - 24;
    const targetH = isStackedSideBySide ? rect.height / 2 - 24 : rect.height - 24;
    const scaleX = targetW > 0 ? targetW / IMAGE_WIDTH : 0.2;
    const scaleY = targetH > 0 ? targetH / IMAGE_HEIGHT : 0.2;
    state.zoom = Math.max(0.1, Math.min(scaleX, scaleY));
    centerImage();
  }

  function applyTransform() {
    const transformStr = `translate(${state.panX}px, ${state.panY}px) scale(${state.zoom})`;
    dom.contentTransforms.forEach((el) => {
      el.style.transform = transformStr;
    });
    dom.zoomLevelDisplay.textContent = `${Math.round(state.zoom * 100)}%`;
  }

  // --- Viewport Interactions: Pan, Zoom, Draw ---
  function setupViewportInteractions() {
    const container = dom.viewportContainer;

    // Wheel zoom
    container.addEventListener("wheel", (e) => {
      e.preventDefault();
      const delta = e.deltaY > 0 ? 0.9 : 1.1;
      const newZoom = Math.max(0.5, Math.min(8.0, state.zoom * delta));
      const rect = container.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      state.panX = mouseX - (mouseX - state.panX) * (newZoom / state.zoom);
      state.panY = mouseY - (mouseY - state.panY) * (newZoom / state.zoom);
      state.zoom = newZoom;
      applyTransform();
    }, { passive: false });

    // Pointer Down (Pan or Start Drawing)
    container.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return; // primary click only
      const imgCoords = clientToImageCoords(e.clientX, e.clientY);
      state.activeDrawingTargetRole = imgCoords.panelRole || "image-a";

      if (state.tool === "pan") {
        state.isPanning = true;
        state.dragStartX = e.clientX - state.panX;
        state.dragStartY = e.clientY - state.panY;
        container.classList.add("is-panning");
        container.setPointerCapture(e.pointerId);
      } else if (state.tool === "draw_rect") {
        state.drawingRect = {
          startX: imgCoords.x,
          startY: imgCoords.y,
          curX: imgCoords.x,
          curY: imgCoords.y,
        };
        container.setPointerCapture(e.pointerId);
      } else if (state.tool === "draw_poly") {
        // Add vertex
        handlePolyClick(imgCoords.x, imgCoords.y);
      }
    });

    // Pointer Move
    container.addEventListener("pointermove", (e) => {
      if (state.isPanning) {
        state.panX = e.clientX - state.dragStartX;
        state.panY = e.clientY - state.dragStartY;
        applyTransform();
      } else if (state.tool === "draw_rect" && state.drawingRect) {
        const coords = clientToImageCoords(e.clientX, e.clientY);
        state.drawingRect.curX = coords.x;
        state.drawingRect.curY = coords.y;
        renderTempRect();
      } else if (state.tool === "draw_poly" && state.drawingPoly.length > 0) {
        const coords = clientToImageCoords(e.clientX, e.clientY);
        renderTempPoly(coords);
      }
    });

    // Pointer Up
    container.addEventListener("pointerup", (e) => {
      if (state.isPanning) {
        state.isPanning = false;
        container.classList.remove("is-panning");
        try { container.releasePointerCapture(e.pointerId); } catch (_) {}
      } else if (state.tool === "draw_rect" && state.drawingRect) {
        try { container.releasePointerCapture(e.pointerId); } catch (_) {}
        finishRectDraw();
      }
    });
  }

  function getActivePanels() {
    let wrap = null;
    if (state.mode === "side-by-side") wrap = dom.sideBySideWrap;
    else if (state.mode === "swipe") wrap = dom.swipeWrap;
    else if (state.mode === "overlay") wrap = dom.overlayWrap;
    else if (state.mode === "difference") wrap = dom.diffWrap;

    if (!wrap) return Array.from(document.querySelectorAll(".viewport-panel"));
    const visiblePanels = Array.from(wrap.querySelectorAll(".viewport-panel")).filter(
      (p) => p.offsetWidth > 0 || p.offsetHeight > 0
    );
    return visiblePanels.length > 0 ? visiblePanels : Array.from(wrap.querySelectorAll(".viewport-panel"));
  }

  function clientToImageCoords(clientX, clientY) {
    const panels = getActivePanels();
    let targetPanel = panels[0] || dom.viewportContainer;

    for (const p of panels) {
      const r = p.getBoundingClientRect();
      if (clientX >= r.left && clientX <= r.right && clientY >= r.top && clientY <= r.bottom) {
        targetPanel = p;
        break;
      }
    }

    const panelRect = targetPanel.getBoundingClientRect();
    const relX = clientX - panelRect.left;
    const relY = clientY - panelRect.top;

    const imgX = (relX - state.panX) / state.zoom;
    const imgY = (relY - state.panY) / state.zoom;

    const panelRole = targetPanel.dataset ? (targetPanel.dataset.panelRole || "image-a") : "image-a";

    return {
      x: Math.round(Math.max(0, Math.min(IMAGE_WIDTH, imgX))),
      y: Math.round(Math.max(0, Math.min(IMAGE_HEIGHT, imgY))),
      panelRole: panelRole,
    };
  }

  // --- Temporary Drawing Helpers ---
  function renderTempRect() {
    if (!state.drawingRect) return;
    const x = Math.min(state.drawingRect.startX, state.drawingRect.curX);
    const y = Math.min(state.drawingRect.startY, state.drawingRect.curY);
    const w = Math.abs(state.drawingRect.curX - state.drawingRect.startX);
    const h = Math.abs(state.drawingRect.curY - state.drawingRect.startY);

    dom.svgOverlays.forEach((svg) => {
      // In side-by-side mode, only render temp shape on the SVG panel being actively drawn on
      if (state.mode === "side-by-side" && svg.dataset.panelRole && svg.dataset.panelRole !== state.activeDrawingTargetRole) {
        return;
      }
      let temp = svg.querySelector(".temp-draw-shape");
      if (!temp) {
        temp = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        temp.classList.add("temp-draw-shape");
        svg.appendChild(temp);
      }
      temp.setAttribute("x", x);
      temp.setAttribute("y", y);
      temp.setAttribute("width", w);
      temp.setAttribute("height", h);
    });
  }

  function finishRectDraw() {
    if (!state.drawingRect) return;
    const x = Math.min(state.drawingRect.startX, state.drawingRect.curX);
    const y = Math.min(state.drawingRect.startY, state.drawingRect.curY);
    const w = Math.abs(state.drawingRect.curX - state.drawingRect.startX);
    const h = Math.abs(state.drawingRect.curY - state.drawingRect.startY);
    const targetRole = state.activeDrawingTargetRole || "image-a";
    state.drawingRect = null;
    clearTempDraw();

    if (w < 8 || h < 8) {
      // Ignored trivial clicks
      return;
    }

    openCreateModal("rectangle", [x, y, w, h], { targetRole: targetRole });
  }

  function handlePolyClick(x, y) {
    // If clicked near first vertex and length >= 3, finish
    if (state.drawingPoly.length >= 3) {
      const first = state.drawingPoly[0];
      const dist = Math.hypot(x - first[0], y - first[1]);
      if (dist < 15) {
        finishPolyDraw();
        return;
      }
    }

    state.drawingPoly.push([x, y]);
    renderTempPoly();
  }

  function renderTempPoly(hoverCoords) {
    if (state.drawingPoly.length === 0) return;
    const pts = [...state.drawingPoly];
    if (hoverCoords) pts.push([hoverCoords.x, hoverCoords.y]);

    const ptsStr = pts.map((p) => `${p[0]},${p[1]}`).join(" ");
    dom.svgOverlays.forEach((svg) => {
      if (state.mode === "side-by-side" && svg.dataset.panelRole && svg.dataset.panelRole !== state.activeDrawingTargetRole) {
        return;
      }
      let temp = svg.querySelector(".temp-draw-poly");
      if (!temp) {
        temp = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
        temp.classList.add("temp-draw-poly", "temp-draw-shape");
        svg.appendChild(temp);
      }
      temp.setAttribute("points", ptsStr);
    });
  }

  function finishPolyDraw() {
    if (state.drawingPoly.length < 3) {
      state.drawingPoly = [];
      clearTempDraw();
      return;
    }
    const coords = [...state.drawingPoly];
    const targetRole = state.activeDrawingTargetRole || "image-a";
    state.drawingPoly = [];
    clearTempDraw();
    openCreateModal("polygon", coords, { targetRole: targetRole });
  }

  function clearTempDraw() {
    dom.svgOverlays.forEach((svg) => {
      const temps = svg.querySelectorAll(".temp-draw-shape");
      temps.forEach((t) => t.remove());
    });
  }

  // --- Swipe & Opacity Handlers ---
  function setSwipePct(pct) {
    state.swipePct = Math.max(0, Math.min(100, pct));
    if (dom.swipeDivider) {
      dom.swipeDivider.style.left = `${state.swipePct}%`;
    }
    if (dom.swipeLayerB) {
      dom.swipeLayerB.style.clipPath = `inset(0 0 0 ${state.swipePct}%)`;
    }
    if (dom.swipeRangeInput) {
      dom.swipeRangeInput.value = state.swipePct;
    }
    const valDisplay = document.getElementById("swipe-val-display");
    if (valDisplay) valDisplay.textContent = `${Math.round(state.swipePct)}%`;
  }

  function setupSwipeDividerDrag() {
    if (!dom.swipeDivider) return;
    let isDragging = false;

    dom.swipeDivider.addEventListener("pointerdown", (e) => {
      isDragging = true;
      dom.swipeDivider.setPointerCapture(e.pointerId);
      e.stopPropagation();
    });

    window.addEventListener("pointermove", (e) => {
      if (!isDragging) return;
      const rect = dom.swipeWrap.getBoundingClientRect();
      const relX = e.clientX - rect.left;
      setSwipePct((relX / rect.width) * 100);
    });

    window.addEventListener("pointerup", (e) => {
      if (isDragging) {
        isDragging = false;
        try { dom.swipeDivider.releasePointerCapture(e.pointerId); } catch (_) {}
      }
    });
  }

  function setOpacityPct(pct) {
    state.opacityPct = Math.max(0, Math.min(100, pct));
    if (dom.overlayLayerB) {
      dom.overlayLayerB.style.opacity = (state.opacityPct / 100).toString();
    }
    if (dom.opacityRangeInput) {
      dom.opacityRangeInput.value = state.opacityPct;
    }
    const valDisplay = document.getElementById("opacity-val-display");
    if (valDisplay) valDisplay.textContent = `${Math.round(state.opacityPct)}%`;
  }

  // --- SVG Annotations Rendering ---
  function renderSvgAnnotations() {
    const pair = REPORT.pairs[state.currentPairIndex] || {};

    dom.svgOverlays.forEach((svg) => {
      // Keep any temp elements, remove old annotation and candidate shapes
      const shapes = svg.querySelectorAll(".annotation-shape, .candidate-shape");
      shapes.forEach((s) => s.remove());

      const svgRole = svg.dataset ? (svg.dataset.panelRole || "combined") : "combined";

      // If in difference mode, render candidate change regions as dashed guide boxes
      if (state.mode === "difference") {
        const candidates = (pair.exploratory_difference_baseline || {}).candidate_regions || [];
        candidates.forEach((cand) => {
          const el = document.createElementNS("http://www.w3.org/2000/svg", "rect");
          const [x, y, w, h] = cand.rectangle_xywh;
          el.setAttribute("x", x);
          el.setAttribute("y", y);
          el.setAttribute("width", w);
          el.setAttribute("height", h);
          el.classList.add("candidate-shape");
          el.setAttribute("stroke-dasharray", "6 3");
          el.setAttribute("tabindex", "0");
          el.setAttribute("role", "button");
          el.setAttribute("aria-label", `Candidate change: ${cand.candidate_id}`);

          const titleEl = document.createElementNS("http://www.w3.org/2000/svg", "title");
          titleEl.textContent = `[Candidate Change] ${cand.candidate_id} (${cand.tentative_category})\n${cand.screening_note}\nMean Delta: ${cand.mean_absolute_difference.toFixed(1)}`;
          el.appendChild(titleEl);

          el.addEventListener("click", (e) => {
            e.stopPropagation();
            const pairId = pair.pair_id || (pair.dates ? pair.dates.join("_") : "unknown");
            openCreateModal("rectangle", cand.rectangle_xywh, {
              label: `Candidate: ${cand.candidate_id} (${cand.tentative_category})`,
              category: cand.tentative_category,
              note: `${cand.screening_note} (Mean Delta: ${cand.mean_absolute_difference.toFixed(1)}, Peak: ${cand.peak_absolute_difference.toFixed(1)})`,
              evidence_links: [
                "method:hg01-photometric-difference-baseline-v1",
                `candidate:${cand.candidate_id}`,
                `pair:${pairId}`,
                `output/hassan-imagery/review/analysis/analysis_${pairId}.json`,
              ],
              targetRole: "pair",
            });
          });

          svg.appendChild(el);
        });
      }

      state.annotations.forEach((ann) => {
        // Multi-comparison filtering: only display annotations relevant to active pair / images
        const currentPairKey = (pair.dates || []).join("_");
        const isTargetPair = ann.target_scope === "pair" || ann.target_scope === "both" || !ann.image_id || ann.image_id === "pair";
        if (isTargetPair) {
          if (ann.pair_id && ann.pair_id !== currentPairKey && ann.pair_id !== pair.pair_id) {
            return;
          }
        } else {
          if (ann.image_id !== pair.image_a_id && ann.image_id !== pair.image_b_id) {
            return;
          }
        }

        // Multi-panel target filtering for side-by-side mode:
        if (state.mode === "side-by-side") {
          if (svgRole === "image-a") {
            const matchesA = isTargetPair || (ann.image_id === pair.image_a_id);
            if (!matchesA) return;
          } else if (svgRole === "image-b") {
            const matchesB = isTargetPair || (ann.image_id === pair.image_b_id);
            if (!matchesB) return;
          }
        }

        let el;
        if (ann.geometry_type === "rectangle") {
          el = document.createElementNS("http://www.w3.org/2000/svg", "rect");
          const [x, y, w, h] = ann.coordinates;
          el.setAttribute("x", x);
          el.setAttribute("y", y);
          el.setAttribute("width", w);
          el.setAttribute("height", h);
        } else if (ann.geometry_type === "polygon") {
          el = document.createElementNS("http://www.w3.org/2000/svg", "polygon");
          const ptsStr = ann.coordinates.map((p) => `${p[0]},${p[1]}`).join(" ");
          el.setAttribute("points", ptsStr);
        }

        if (el) {
          el.classList.add("annotation-shape");
          if (ann.category) el.classList.add(`cat-${ann.category}`);
          if (ann.annotation_id === state.selectedAnnotationId) {
            el.classList.add("shape-selected");
          }
          el.setAttribute("tabindex", "0");
          el.setAttribute("role", "button");
          el.setAttribute("aria-label", `${ann.label} (${ann.category || "feature"})`);

          // Accessible title tooltip
          const titleEl = document.createElementNS("http://www.w3.org/2000/svg", "title");
          titleEl.textContent = `${ann.label}: ${ann.note || ""}`;
          el.appendChild(titleEl);

          // Click / select
          el.addEventListener("click", (e) => {
            e.stopPropagation();
            selectAnnotation(ann.annotation_id);
          });
          el.addEventListener("keydown", (e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              selectAnnotation(ann.annotation_id);
            }
          });

          svg.appendChild(el);
        }
      });
    });
  }

  function renderAnnotationsList() {
    renderSvgAnnotations();
    const countEl = document.getElementById("annotation-count-badge");

    if (!dom.annotationList) return;

    const pair = REPORT.pairs[state.currentPairIndex] || {};
    const pairId = (pair.dates || []).join("_");
    const activeImageA = pair.image_a_id;
    const activeImageB = pair.image_b_id;
    const searchQuery = (dom.annSearchInput ? dom.annSearchInput.value : "").trim().toLowerCase();

    // Filter annotations relevant to current pair comparison and search query
    const relevantAnnotations = state.annotations.filter((ann) => {
      // Relevance to active pair comparison:
      const matchesPair = !ann.pair_id || ann.pair_id === pairId ||
                          ann.image_id === activeImageA || ann.image_id === activeImageB ||
                          ann.target_scope === "pair" || ann.image_id === "pair";
      if (!matchesPair) return false;

      // Filter by search query if provided:
      if (searchQuery) {
        const matchesLabel = (ann.label || "").toLowerCase().includes(searchQuery);
        const matchesNote = (ann.note || "").toLowerCase().includes(searchQuery);
        const matchesCategory = (ann.category || "").toLowerCase().includes(searchQuery);
        const matchesId = (ann.annotation_id || "").toLowerCase().includes(searchQuery);
        if (!matchesLabel && !matchesNote && !matchesCategory && !matchesId) {
          return false;
        }
      }
      return true;
    });

    if (countEl) {
      countEl.textContent = relevantAnnotations.length;
    }

    if (relevantAnnotations.length === 0) {
      if (state.annotations.length === 0) {
        dom.annotationList.innerHTML = `<p style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px 0;">No annotations yet. Select 'Draw Rectangle' or 'Draw Polygon' to create one.</p>`;
      } else if (searchQuery) {
        dom.annotationList.innerHTML = `<p style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px 0;">No annotations match the search query "${escapeHtml(searchQuery)}".</p>`;
      } else {
        dom.annotationList.innerHTML = `<p style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px 0;">No annotations recorded for this pair comparison (${escapeHtml(pairId || "active pair")}).</p>`;
      }
      return;
    }

    let html = "";
    relevantAnnotations.forEach((ann) => {
      const isSel = ann.annotation_id === state.selectedAnnotationId;
      const geoStr = ann.geometry_type === "rectangle"
        ? `Rect [${ann.coordinates.join(", ")}]`
        : `Poly (${ann.coordinates.length} pts)`;

      const isTargetPair = ann.target_scope === "pair" || ann.target_scope === "both" || !ann.image_id || ann.image_id === "pair";
      let targetBadge;
      if (isTargetPair) {
        targetBadge = '<span class="badge badge-candidate" title="Applies to pair comparison">Pair</span>';
      } else if (ann.image_id === pair.image_b_id) {
        targetBadge = '<span class="badge badge-info" title="Observation on Image B">Image B</span>';
      } else {
        targetBadge = '<span class="badge badge-info" title="Observation on Image A">Image A</span>';
      }

      html += `
        <div class="annotation-item ${isSel ? "is-selected" : ""}" data-id="${escapeHtml(ann.annotation_id)}">
          <div class="annotation-item-header">
            <span class="annotation-title">${escapeHtml(ann.label)}</span>
            <div style="display:flex;gap:4px;align-items:center;">
              ${targetBadge}
              <span class="badge badge-info">${escapeHtml(ann.category || "feature")}</span>
            </div>
          </div>
          <div class="annotation-note">${escapeHtml(ann.note || "No note recorded")}</div>
          <div class="annotation-meta-line">
            <span>${geoStr} &middot; v${ann.version || 1}</span>
            <div class="annotation-actions">
              <button class="edit-ann-btn" data-id="${escapeHtml(ann.annotation_id)}" title="Edit">Edit</button>
              <button class="del-ann-btn" data-id="${escapeHtml(ann.annotation_id)}" title="Delete" style="color:var(--status-danger-text)">Delete</button>
            </div>
          </div>
        </div>
      `;
    });

    dom.annotationList.innerHTML = html;

    // Attach list item clicks
    dom.annotationList.querySelectorAll(".annotation-item").forEach((item) => {
      item.addEventListener("click", () => {
        selectAnnotation(item.dataset.id);
      });
    });

    dom.annotationList.querySelectorAll(".edit-ann-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        openEditModal(btn.dataset.id);
      });
    });

    dom.annotationList.querySelectorAll(".del-ann-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteAnnotation(btn.dataset.id);
      });
    });
  }

  function selectAnnotation(annId) {
    state.selectedAnnotationId = annId;
    renderAnnotationsList();

    // Center viewport on selected annotation
    const ann = state.annotations.find((a) => a.annotation_id === annId);
    if (ann) {
      let cx = 600, cy = 450;
      if (ann.geometry_type === "rectangle") {
        cx = ann.coordinates[0] + ann.coordinates[2] / 2;
        cy = ann.coordinates[1] + ann.coordinates[3] / 2;
      } else if (ann.geometry_type === "polygon" && ann.coordinates.length > 0) {
        const xs = ann.coordinates.map((p) => p[0]);
        const ys = ann.coordinates.map((p) => p[1]);
        cx = (Math.min(...xs) + Math.max(...xs)) / 2;
        cy = (Math.min(...ys) + Math.max(...ys)) / 2;
      }
      const rect = dom.viewportContainer.getBoundingClientRect();
      const panelWidth = state.mode === "side-by-side" ? rect.width / 2 : rect.width;
      state.panX = panelWidth / 2 - cx * state.zoom;
      state.panY = rect.height / 2 - cy * state.zoom;
      applyTransform();
    }
  }

  // --- Modal Forms for Create & Edit ---
  let modalActiveAnnotation = null;

  function openCreateModal(geometryType, coords, prefillData) {
    state.lastFocusedElement = document.activeElement;
    const pair = REPORT.pairs[state.currentPairIndex] || {};
    const newId = `ann-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    const nowIso = new Date().toISOString();
    prefillData = prefillData || {};

    const targetRole = prefillData.targetRole || "image-a";
    let initialTarget = "image-a";
    let imageId = pair.image_a_id || "unknown-image-a";
    let targetScope = "image";

    if (targetRole === "image-b") {
      initialTarget = "image-b";
      imageId = pair.image_b_id || "unknown-image-b";
    } else if (targetRole === "pair") {
      initialTarget = "pair";
      imageId = "pair";
      targetScope = "pair";
    }

    modalActiveAnnotation = {
      annotation_id: newId,
      image_id: imageId,
      pair_id: (pair.dates || []).join("_"),
      target_scope: targetScope,
      geometry_type: geometryType,
      coordinates: coords,
      label: prefillData.label || "",
      category: prefillData.category || "water_body",
      note: prefillData.note || "",
      author_id: "analyst-hassan",
      created_at_utc: nowIso,
      updated_at_utc: nowIso,
      version: 1,
      evidence_links: prefillData.evidence_links || ["output/hassan-imagery/review/pair-validation.json"],
      visibility: "local",
      _isNew: true,
    };

    dom.modalTitle.textContent = `New ${geometryType === "rectangle" ? "Rectangle" : "Polygon"} Annotation`;
    if (dom.annTargetSelect) dom.annTargetSelect.value = initialTarget;
    dom.annLabelInput.value = modalActiveAnnotation.label;
    dom.annCategorySelect.value = modalActiveAnnotation.category;
    dom.annNoteInput.value = modalActiveAnnotation.note;
    if (dom.annCoordsInput) dom.annCoordsInput.value = JSON.stringify(coords);
    if (dom.annCoordsDisplay) dom.annCoordsDisplay.textContent = JSON.stringify(coords);
    dom.modalDeleteBtn.style.display = "none";
    dom.annotationModal.style.display = "flex";
    dom.annLabelInput.focus();
  }

  function openEditModal(annId) {
    const ann = state.annotations.find((a) => a.annotation_id === annId);
    if (!ann) return;

    state.lastFocusedElement = document.activeElement;
    modalActiveAnnotation = JSON.parse(JSON.stringify(ann));
    modalActiveAnnotation._isNew = false;

    const pair = REPORT.pairs[state.currentPairIndex] || {};
    let targetVal = "image-a";
    if (ann.target_scope === "pair" || ann.image_id === "pair") {
      targetVal = "pair";
    } else if (ann.image_id === pair.image_b_id) {
      targetVal = "image-b";
    }
    modalActiveAnnotation._initialTarget = targetVal;

    dom.modalTitle.textContent = "Edit Annotation";
    if (dom.annTargetSelect) dom.annTargetSelect.value = targetVal;
    dom.annLabelInput.value = ann.label || "";
    dom.annCategorySelect.value = ann.category || "other";
    dom.annNoteInput.value = ann.note || "";
    if (dom.annCoordsInput) dom.annCoordsInput.value = JSON.stringify(ann.coordinates);
    if (dom.annCoordsDisplay) dom.annCoordsDisplay.textContent = JSON.stringify(ann.coordinates);
    dom.modalDeleteBtn.style.display = "inline-flex";
    dom.annotationModal.style.display = "flex";
    dom.annLabelInput.focus();
  }

  function closeModal() {
    dom.annotationModal.style.display = "none";
    modalActiveAnnotation = null;
    setTool("pan");
    if (state.lastFocusedElement && typeof state.lastFocusedElement.focus === "function") {
      state.lastFocusedElement.focus();
      state.lastFocusedElement = null;
    }
  }

  async function saveModalAnnotation() {
    if (!modalActiveAnnotation) return;
    const label = dom.annLabelInput.value.trim();
    if (!label) {
      alert("Please enter a feature label.");
      dom.annLabelInput.focus();
      return;
    }

    const pair = REPORT.pairs[state.currentPairIndex] || {};
    const selectedTarget = dom.annTargetSelect ? dom.annTargetSelect.value : "image-a";
    const isNew = Boolean(modalActiveAnnotation._isNew);

    // Build candidate draft without mutating modalActiveAnnotation state destructively before confirmation
    const draft = Object.assign({}, modalActiveAnnotation);

    if (isNew) {
      if (selectedTarget === "pair") {
        draft.target_scope = "pair";
        draft.image_id = "pair";
        draft.pair_id = (pair.dates || []).join("_");
      } else if (selectedTarget === "image-b") {
        draft.target_scope = "image";
        draft.image_id = pair.image_b_id || "unknown-image-b";
        draft.pair_id = (pair.dates || []).join("_");
      } else {
        draft.target_scope = "image";
        draft.image_id = pair.image_a_id || "unknown-image-a";
        draft.pair_id = (pair.dates || []).join("_");
      }
    } else {
      // Existing annotation: only update target if user explicitly modified the dropdown
      if (modalActiveAnnotation._initialTarget && dom.annTargetSelect && dom.annTargetSelect.value !== modalActiveAnnotation._initialTarget) {
        if (selectedTarget === "pair") {
          draft.target_scope = "pair";
          draft.image_id = "pair";
          draft.pair_id = (pair.dates || []).join("_");
        } else if (selectedTarget === "image-b") {
          draft.target_scope = "image";
          draft.image_id = pair.image_b_id;
        } else {
          draft.target_scope = "image";
          draft.image_id = pair.image_a_id;
        }
      }
    }

    // Geometry keyboard editing: parse updated coordinates if modified
    if (dom.annCoordsInput && dom.annCoordsInput.value.trim()) {
      try {
        let raw = dom.annCoordsInput.value.trim();
        if (!raw.startsWith("[") && raw.includes(",")) {
          raw = `[${raw}]`;
        }
        const parsedCoords = JSON.parse(raw);
        if (Array.isArray(parsedCoords)) {
          draft.coordinates = parsedCoords;
        }
      } catch (coordsErr) {
        alert("Invalid coordinate format. Please provide valid numbers as [x, y, w, h] or [[x, y], ...].");
        dom.annCoordsInput.focus();
        return;
      }
    }

    draft.label = label;
    draft.category = dom.annCategorySelect.value;
    draft.note = dom.annNoteInput.value.trim();
    draft.updated_at_utc = new Date().toISOString();

    const action = isNew ? "create" : "update";
    const syncRes = await syncAnnotationToBackend(draft, action);

    if (syncRes && syncRes.ok === false) {
      const errMsg = (syncRes.error && (syncRes.error.detail || syncRes.error.error)) || `HTTP ${syncRes.status}`;
      alert(`Save failed: Server rejected annotation (${errMsg}). Changes were not saved.`);
      return;
    }

    // Acknowledged success: commit changes to active annotation and state
    delete draft._isNew;
    delete draft._initialTarget;

    if (syncRes && syncRes.ok && syncRes.data) {
      modalActiveAnnotation = syncRes.data;
    } else {
      if (!isNew && (!syncRes || !syncRes.httpAvailable)) {
        draft.version = (draft.version || 1) + 1;
      }
      modalActiveAnnotation = draft;
    }

    if (isNew) {
      state.annotations.push(modalActiveAnnotation);
    } else {
      const idx = state.annotations.findIndex((a) => a.annotation_id === modalActiveAnnotation.annotation_id);
      if (idx !== -1) {
        state.annotations[idx] = modalActiveAnnotation;
      }
    }

    saveAnnotationsToStorage();
    renderAnnotationsList();
    renderSvgAnnotations();
    closeModal();
  }

  function deleteCurrentModalAnnotation() {
    if (!modalActiveAnnotation) return;
    deleteAnnotation(modalActiveAnnotation.annotation_id);
    closeModal();
  }

  async function deleteAnnotation(annId) {
    if (!confirm("Are you sure you want to delete this annotation?")) return;
    const targetAnn = state.annotations.find((a) => a.annotation_id === annId);
    if (!targetAnn) return;

    const syncRes = await syncAnnotationToBackend(targetAnn, "delete");
    if (syncRes && syncRes.ok === false) {
      const errMsg = (syncRes.error && (syncRes.error.detail || syncRes.error.error)) || `HTTP ${syncRes.status}`;
      alert(`Delete failed: Server rejected deletion (${errMsg}). Annotation was not removed.`);
      return;
    }

    state.annotations = state.annotations.filter((a) => a.annotation_id !== annId);
    if (state.selectedAnnotationId === annId) {
      state.selectedAnnotationId = null;
    }
    saveAnnotationsToStorage();
    renderAnnotationsList();
    renderSvgAnnotations();
  }

  // --- Export & Import Flow with Client Schema Validation ---
  const VALID_CATEGORIES = new Set([
    "water_body",
    "agriculture",
    "urban",
    "coastline",
    "cloud_or_haze",
    "diagnostic_patch",
    "sensor_artifact",
    "other",
  ]);
  const UNSAFE_URI_PREFIXES = ["javascript:", "data:", "vbscript:"];

  function validateAnnotationClient(ann) {
    const errors = [];
    if (!ann || typeof ann !== "object" || Array.isArray(ann)) {
      return ["Annotation must be a non-null JSON object"];
    }
    if (typeof ann.annotation_id !== "string" || !ann.annotation_id.trim()) {
      errors.push("Missing or invalid 'annotation_id'");
    }
    if (typeof ann.author_id !== "string" || !ann.author_id.trim()) {
      errors.push("Missing or invalid 'author_id'");
    }
    const targetScope = ann.target_scope || "image";
    if (targetScope !== "image" && targetScope !== "pair") {
      errors.push(`Invalid 'target_scope': ${targetScope}; expected 'image' or 'pair'`);
    } else if (targetScope === "image") {
      if (typeof ann.image_id !== "string" || !ann.image_id.trim()) {
        errors.push("Image-scoped annotation requires a non-empty 'image_id'");
      }
    } else if (targetScope === "pair") {
      if (typeof ann.pair_id !== "string" || !ann.pair_id.trim()) {
        errors.push("Pair-scoped annotation requires a non-empty 'pair_id'");
      }
    }
    if (typeof ann.label !== "string" || !ann.label.trim()) {
      errors.push("Missing or empty 'label'");
    }
    const cat = ann.category || "other";
    if (!VALID_CATEGORIES.has(cat)) {
      errors.push(`Invalid category '${cat}'`);
    }
    if (typeof ann.version !== "number" || !Number.isInteger(ann.version) || ann.version < 1) {
      errors.push("'version' must be an integer >= 1");
    }
    for (const f of ["created_at_utc", "updated_at_utc"]) {
      const v = ann[f];
      if (typeof v !== "string" || !v.trim() || isNaN(Date.parse(v))) {
        errors.push(`'${f}' must be a valid ISO 8601 date string`);
      } else if (!/(?:Z|[+-]\d{2}:?\d{2})$/.test(v.trim())) {
        errors.push(`'${f}' must include a timezone offset (e.g. 'Z' or '+00:00')`);
      }
    }
    if (ann.created_at_utc && ann.updated_at_utc) {
      if (Date.parse(ann.created_at_utc) > Date.parse(ann.updated_at_utc)) {
        errors.push("created_at_utc cannot be after updated_at_utc");
      }
    }
    if (ann.visibility && ann.visibility !== "local") {
      errors.push("Prototype annotations must have visibility='local'");
    }
    if (ann.evidence_links) {
      if (!Array.isArray(ann.evidence_links)) {
        errors.push("'evidence_links' must be an array of strings");
      } else {
        for (const link of ann.evidence_links) {
          if (typeof link !== "string") {
            errors.push("Evidence links must be strings");
            break;
          }
          const lower = link.trim().toLowerCase();
          if (UNSAFE_URI_PREFIXES.some((p) => lower.startsWith(p))) {
            errors.push(`Unsafe evidence link scheme rejected: '${link}'`);
            break;
          }
        }
      }
    }
    if (!["rectangle", "polygon"].includes(ann.geometry_type)) {
      errors.push(`Invalid 'geometry_type': ${ann.geometry_type}`);
    } else if (ann.geometry_type === "rectangle") {
      if (!Array.isArray(ann.coordinates) || ann.coordinates.length !== 4) {
        errors.push("Rectangle coordinates must be [x, y, width, height]");
      } else {
        const [x, y, w, h] = ann.coordinates;
        if (![x, y, w, h].every((n) => typeof n === "number" && Number.isFinite(n))) {
          errors.push("Rectangle coordinates must be finite numbers");
        } else {
          if (w <= 0 || h <= 0) errors.push(`Rectangle dimensions must be positive, got [w=${w}, h=${h}]`);
          if (x < 0 || y < 0) errors.push(`Rectangle coordinates must be >= 0, got [x=${x}, y=${y}]`);
          if (x + w > IMAGE_WIDTH + 1e-4 || y + h > IMAGE_HEIGHT + 1e-4) {
            errors.push(`Rectangle exceeds image bounds (${IMAGE_WIDTH}x${IMAGE_HEIGHT})`);
          }
        }
      }
    } else if (ann.geometry_type === "polygon") {
      if (!Array.isArray(ann.coordinates) || ann.coordinates.length < 3) {
        errors.push("Polygon must contain at least 3 vertices [[x, y], ...]");
      } else {
        let polyErr = false;
        for (let i = 0; i < ann.coordinates.length; i++) {
          const pt = ann.coordinates[i];
          if (!Array.isArray(pt) || pt.length !== 2 || !pt.every((n) => typeof n === "number" && Number.isFinite(n))) {
            errors.push(`Polygon vertex ${i} must be [x, y] finite numbers`);
            polyErr = true;
            break;
          }
          if (pt[0] < 0 || pt[0] > IMAGE_WIDTH || pt[1] < 0 || pt[1] > IMAGE_HEIGHT) {
            errors.push(`Polygon vertex ${i} (${pt[0]}, ${pt[1]}) exceeds bounds (${IMAGE_WIDTH}x${IMAGE_HEIGHT})`);
            polyErr = true;
            break;
          }
        }
        if (!polyErr) {
          const xs = ann.coordinates.map((p) => p[0]);
          const ys = ann.coordinates.map((p) => p[1]);
          if (Math.max(...xs) - Math.min(...xs) < 1e-4 && Math.max(...ys) - Math.min(...ys) < 1e-4) {
            errors.push("Polygon is degenerate: all vertices are identical");
          } else {
            const n = ann.coordinates.length;
            let area = 0;
            for (let i = 0; i < n; i++) {
              const j = (i + 1) % n;
              area += ann.coordinates[i][0] * ann.coordinates[j][1] - ann.coordinates[j][0] * ann.coordinates[i][1];
            }
            area = 0.5 * Math.abs(area);
            if (area < 1e-4) {
              errors.push("Polygon is degenerate: area is zero or vertices are collinear");
            }
          }
        }
      }
    }
    return errors;
  }

  function exportAnnotations() {
    const payload = {
      schema_version: 1,
      domain: "imagery_annotations",
      storage_mode: "local_prototype",
      exported_at_utc: new Date().toISOString(),
      pair_id: (REPORT.pairs[state.currentPairIndex] || {}).dates?.join("_"),
      count: state.annotations.length,
      annotations: state.annotations,
    };

    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    const dateStr = new Date().toISOString().slice(0, 10);
    a.href = url;
    a.download = `nvip-annotations-${dateStr}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  function handleImportFile(e) {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (event) => {
      try {
        const text = event.target.result;
        let data;
        try {
          data = JSON.parse(text);
        } catch (jsonErr) {
          alert(`Import failed: Invalid JSON syntax (${jsonErr.message})`);
          return;
        }

        if (!Array.isArray(data) && data && typeof data === "object") {
          if (data.schema_version !== undefined && data.schema_version !== 1) {
            alert(`Import rejected! Unsupported schema_version: ${data.schema_version}; expected 1.`);
            return;
          }
        }

        let list = Array.isArray(data) ? data : (data && data.annotations);
        if (!Array.isArray(list)) {
          alert("Import failed: JSON must contain an 'annotations' array.");
          return;
        }

        // Validate all items atomically before modifying state
        const validationFailures = [];
        const seenBatchIds = new Set();
        list.forEach((item, idx) => {
          if (!item || typeof item !== "object") {
            validationFailures.push(`Item #${idx + 1}: must be a JSON object`);
            return;
          }
          if (item.annotation_id) {
            if (seenBatchIds.has(item.annotation_id)) {
              validationFailures.push(`Item #${idx + 1}: duplicate annotation_id '${item.annotation_id}' in batch`);
            }
            seenBatchIds.add(item.annotation_id);
          }
          const errs = validateAnnotationClient(item);
          if (errs.length > 0) {
            const id = (item && item.annotation_id) || `Item #${idx + 1}`;
            validationFailures.push(`${id}: ${errs.join("; ")}`);
          }
        });

        if (validationFailures.length > 0) {
          const preview = validationFailures.slice(0, 4).join("\n");
          const extra = validationFailures.length > 4 ? `\n...and ${validationFailures.length - 4} more error(s)` : "";
          alert(`Import rejected! Found ${validationFailures.length} schema violation(s). No annotations were imported.\n\n${preview}${extra}`);
          return;
        }

        // Submit the whole import in one transaction before changing client state.
        if (window.location && window.location.protocol && window.location.protocol.startsWith("http")) {
          const actorId = state.currentActorId || "analyst-hassan";
          const response = await fetch("/api/v1/annotations/batch", {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-Actor-Id": actorId },
            body: JSON.stringify({ schema_version: 1, annotations: list }),
          });
          const result = await response.json();
          if (!response.ok) {
            alert(`Import failed: ${result.detail || result.error || `HTTP ${response.status}`}. No annotations were imported.`);
            return;
          }
          if (!Array.isArray(result.annotations)) {
            throw new Error("Server returned no annotation records; reload to reconcile stored data.");
          }
          list = result.annotations;
        }

        // Atomic merge / update
        let updatedCount = 0;
        let insertedCount = 0;
        list.forEach((item) => {
          const existingIdx = state.annotations.findIndex((a) => a.annotation_id === item.annotation_id);
          if (existingIdx !== -1) {
            state.annotations[existingIdx] = item;
            updatedCount++;
          } else {
            state.annotations.push(item);
            insertedCount++;
          }
        });

        saveAnnotationsToStorage();
        renderAnnotationsList();
        renderSvgAnnotations();

        alert(`Import successful: ${insertedCount} new, ${updatedCount} updated annotation(s). Total active: ${state.annotations.length}.`);
      } catch (err) {
        alert(`Unexpected import error: ${err.message}`);
      } finally {
        dom.importFileInput.value = "";
      }
    };
    reader.readAsText(file);
  }

  function resetSampleAnnotations() {
    if (!confirm("Reset all annotations to the curated reference set? Any unexported local changes will be replaced.")) return;
    const oldAnnotations = [...state.annotations];

    // If HTTP connected, synchronize with backend before modifying local state
    if (window.location && window.location.protocol && window.location.protocol.startsWith("http")) {
      (async () => {
        for (const old of oldAnnotations) {
          if (!SAMPLES.some((s) => s.annotation_id === old.annotation_id)) {
            const res = await syncAnnotationToBackend(old, "delete");
            if (res && res.ok === false) {
              const errMsg = (res.error && (res.error.detail || res.error.error)) || `HTTP ${res.status}`;
              alert(`Reset failed: Server rejected deletion of '${old.annotation_id}' (${errMsg}). Reset aborted.`);
              return;
            }
          }
        }
        for (const sample of SAMPLES) {
          const res = await syncAnnotationToBackend(sample, "upsert");
          if (res && res.ok === false) {
            const errMsg = (res.error && (res.error.detail || res.error.error)) || `HTTP ${res.status}`;
            alert(`Reset failed: Server rejected sample '${sample.annotation_id}' (${errMsg}). Reset aborted.`);
            return;
          }
        }
        state.annotations = JSON.parse(JSON.stringify(SAMPLES));
        state.selectedAnnotationId = null;
        saveAnnotationsToStorage();
        renderAnnotationsList();
        renderSvgAnnotations();
      })();
      return;
    }

    state.annotations = JSON.parse(JSON.stringify(SAMPLES));
    state.selectedAnnotationId = null;
    saveAnnotationsToStorage();
    renderAnnotationsList();
    renderSvgAnnotations();
  }

  // --- Keyboard Shortcuts ---
  function handleGlobalKeyDown(e) {
    // Ignore when focus is inside text input/textarea
    if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      if (e.key === "Escape" && dom.annotationModal.style.display === "flex") {
        closeModal();
      }
      return;
    }

    if (e.key === "1") setComparisonMode("side-by-side");
    else if (e.key === "2") setComparisonMode("swipe");
    else if (e.key === "3") setComparisonMode("overlay");
    else if (e.key === "4") setComparisonMode("difference");
    else if (e.key === "v" || e.key === "V") setTool("pan");
    else if (e.key === "r" || e.key === "R") setTool("draw_rect");
    else if (e.key === "p" || e.key === "P") setTool("draw_poly");
    else if (e.key === "+" || e.key === "=") zoomStep(1.25);
    else if (e.key === "-" || e.key === "_") zoomStep(0.8);
    else if (e.key === "0") { state.zoom = 1.0; centerImage(); }
    else if (e.key === "f" || e.key === "F") fitToContainer();
    else if (e.key === "Escape") {
      if (dom.annotationModal.style.display === "flex") {
        closeModal();
      } else if (state.tool === "draw_poly" && state.drawingPoly.length > 0) {
        state.drawingPoly = [];
        clearTempDraw();
      }
    } else if (e.key === "Enter" && state.tool === "draw_poly" && state.drawingPoly.length >= 3) {
      finishPolyDraw();
    } else if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) {
      const step = e.shiftKey ? 10 : 50;
      if (e.key === "ArrowUp") state.panY += step;
      if (e.key === "ArrowDown") state.panY -= step;
      if (e.key === "ArrowLeft") state.panX += step;
      if (e.key === "ArrowRight") state.panX -= step;
      applyTransform();
      e.preventDefault();
    }
  }

  // --- Utility ---
  function escapeHtml(str) {
    if (str == null) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Start app on DOMContentLoaded
  function runInit() {
    try {
      init();
    } catch (err) {
      console.error("NVIP Init Error:", err);
      window.__nvip_init_error = (err && err.message) + "\n" + (err && err.stack);
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", runInit);
  } else {
    runInit();
  }
})();
