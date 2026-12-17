/* Premiere Editorial Studio — Review Room client. All user content is inserted as text nodes. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const clamp = (value, low, high) => Math.min(Math.max(value, low), high);
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const DEFAULT_PLACEHOLDER = "What should change here?\nSay what you see, where, and what you want instead.";
  const STATUS_LABELS = { open: "Open", resolved: "Resolved", wontfix: "Wontfix" };
  const EFFECT_LABELS = { title: "Title", caption: "Caption", sound: "Sound", sfx: "SFX", music: "Music", grade: "Grade", transition: "Transition", overlay: "Overlay", vfx: "VFX", "3d": "3D", other: "Effect" };

  const S = {
    data: null, comments: [], loadedVersion: null, duration: 0, fps: 30,
    selectedAnchor: { kind: "moment", start: 0, end: 0 },
    filter: "all", editingId: null, online: true, submitting: false, connecting: false,
    pollTimer: null, pollMs: 1500, raf: null, toastTimer: null, pendingSeek: null, highlightId: null,
  };

  const video = $("video");
  const videoFrame = $("videoFrame");
  const viewport = $("viewport");
  const timelineEl = $("timeline");
  const composer = $("composer");
  const bodyInput = $("commentBody");
  const commentsList = $("commentsList");
  const versionSelect = $("versionSelect");

  function h(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "dataset") Object.assign(node.dataset, value);
      else if (key === "style" && typeof value === "object") Object.assign(node.style, value);
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2).toLowerCase(), value);
      else if (value === true) node.setAttribute(key, "");
      else node.setAttribute(key, String(value));
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function pad2(value) { return String(Math.max(0, Math.floor(value))).padStart(2, "0"); }
  function timecode(seconds, fps = S.fps) {
    const rate = Math.max(1, Math.round(Number(fps) || 30));
    let frames = Math.max(0, Math.round((Number(seconds) || 0) * rate));
    const ff = frames % rate; frames = Math.floor(frames / rate);
    const ss = frames % 60; frames = Math.floor(frames / 60);
    const mm = frames % 60; const hh = Math.floor(frames / 60);
    return `${pad2(hh)}:${pad2(mm)}:${pad2(ss)}:${pad2(ff)}`;
  }
  function mmss(seconds) {
    const value = Math.max(0, Number(seconds) || 0);
    const minutes = Math.floor(value / 60);
    return `${pad2(minutes)}:${(value - minutes * 60).toFixed(2).padStart(5, "0")}`;
  }
  function rangeText(start, end) { return Math.abs(end - start) < 0.0001 ? mmss(start) : `${mmss(start)}–${mmss(end)}`; }
  function effectLabel(kind) { return EFFECT_LABELS[kind] || "Effect"; }
  function currentVersionIsLatest() { return !!S.data && S.data.version === S.data.current_version; }
  function dateLabel(iso) {
    const date = new Date(iso);
    if (Number.isNaN(date.getTime())) return "";
    return date.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function findCut(id) { return S.data ? S.data.manifest.cuts.find((cut) => cut.id === id) : null; }
  function findEffect(id) { return S.data ? S.data.manifest.effects.find((effect) => effect.id === id) : null; }
  function cutNumber(id) { const index = S.data ? S.data.manifest.cuts.findIndex((cut) => cut.id === id) : -1; return index >= 0 ? pad2(index + 1) : "—"; }

  function showToast(message, kind = "info") {
    const toast = $("toast");
    toast.textContent = message;
    toast.classList.toggle("is-error", kind === "error");
    toast.classList.add("is-visible");
    window.clearTimeout(S.toastTimer);
    S.toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 3400);
  }

  async function api(path, options = {}) {
    let response;
    try {
      response = await fetch(path, { cache: "no-store", ...options });
    } catch (error) {
      const wrapped = new Error("Preview server is unreachable."); wrapped.network = true; throw wrapped;
    }
    let payload = null;
    const text = await response.text();
    if (text) { try { payload = JSON.parse(text); } catch (error) { payload = null; } }
    if (!response.ok) {
      const message = payload && payload.error && payload.error.message ? payload.error.message : `Request failed (${response.status}).`;
      const failure = new Error(message); failure.status = response.status; failure.network = false; throw failure;
    }
    return payload;
  }

  function setOnline(nextOnline) {
    const wasOnline = S.online;
    S.online = nextOnline;
    $("connectionBanner").hidden = nextOnline;
    const pill = $("serverStatus");
    pill.classList.toggle("is-live", nextOnline);
    pill.classList.toggle("is-offline", !nextOnline);
    $("serverStatusText").textContent = nextOnline ? "Live local" : "Offline";
    composer.classList.toggle("is-offline", !nextOnline);
    setComposerState();
    if (nextOnline && !wasOnline) showToast("Preview server restored. Notes can be saved again.");
  }

  function updatePlayingState() {
    const playing = !video.paused && !video.ended;
    document.body.dataset.playing = playing ? "true" : "false";
    $("playButton").setAttribute("aria-label", playing ? "Pause" : "Play");
    $("bigPlay").setAttribute("aria-label", playing ? "Pause review" : "Play review");
    if (playing) startTick();
  }

  function updateMutedState() {
    document.body.dataset.muted = video.muted || video.volume === 0 ? "true" : "false";
    $("muteButton").setAttribute("aria-label", video.muted ? "Unmute" : "Mute");
  }

  function updatePlayhead() {
    if (!S.data) return;
    const current = clamp(Number(video.currentTime) || 0, 0, S.duration || 0);
    const usable = Math.max(1, timelineEl.clientWidth - 24);
    const ratio = S.duration > 0 ? clamp(current / S.duration, 0, 1) : 0;
    $("playhead").style.left = `${12 + usable * ratio}px`;
    $("currentTC").textContent = timecode(current);
    $("totalTC").textContent = timecode(S.duration);
    if (S.selectedAnchor && S.selectedAnchor.kind === "moment" && !S.editingId) {
      S.selectedAnchor = { kind: "moment", start: current, end: current };
      updateAnchorUI();
    }
  }

  function startTick() {
    if (S.raf !== null) return;
    const tick = () => {
      updatePlayhead();
      if (!video.paused && !video.ended) S.raf = window.requestAnimationFrame(tick);
      else S.raf = null;
    };
    S.raf = window.requestAnimationFrame(tick);
  }

  function renderVersions() {
    if (!S.data) return;
    versionSelect.replaceChildren();
    for (const version of S.data.versions) {
      const option = h("option", { value: String(version) }, `Cut ${pad2(version)}${version === S.data.current_version ? " · latest" : ""}`);
      versionSelect.append(option);
    }
    versionSelect.value = String(S.data.version);
    $("footerVersion").textContent = `Studio v0.1.0 · Cut ${pad2(S.data.version)}`;
  }

  function renderRuler() {
    const ruler = $("ruler"); ruler.replaceChildren();
    const steps = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300];
    const step = steps.find((candidate) => S.duration / candidate <= 10) || Math.ceil(S.duration / 10);
    const count = Math.floor(S.duration / step + 0.0001);
    for (let i = 0; i <= count; i += 1) {
      const seconds = Math.min(i * step, S.duration);
      const left = S.duration > 0 ? (seconds / S.duration) * 100 : 0;
      const label = S.duration >= 90 ? `${Math.floor(seconds / 60)}:${pad2(seconds % 60)}` : `${Number.isInteger(step) ? seconds.toFixed(0) : seconds.toFixed(1)}s`;
      ruler.append(h("span", { class: "tick", style: { left: `${left}%` } }, h("span", {}, label)));
      if (i < count) ruler.append(h("span", { class: "tick is-quarter", style: { left: `${((seconds + step / 2) / S.duration) * 100}%` } }));
    }
  }

  function selectAnchor(kind, id, { focus = false, seek = true } = {}) {
    if (!S.data) return;
    if (kind === "cut" || kind === "effect") {
      const target = kind === "cut" ? findCut(id) : findEffect(id);
      if (!target) return;
      S.selectedAnchor = { kind, target_id: id };
      pauseVideo();
      if (seek) seekTo(target.start, false);
    } else {
      pauseVideo();
      const time = clamp(Number(video.currentTime) || 0, 0, S.duration);
      S.selectedAnchor = { kind: "moment", start: time, end: time };
    }
    updateSelectionUI();
    updateAnchorUI();
    if (focus && currentVersionIsLatest() && S.online) {
      focusComposer();
    }
  }

  function focusComposer() {
    bodyInput.focus({ preventScroll: false });
    if (window.innerWidth <= 1040) composer.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "center" });
  }

  function updateSelectionUI() {
    const selected = S.selectedAnchor;
    document.querySelectorAll(".timeline-segment, .ledger-item").forEach((node) => {
      const active = !!selected && (selected.kind === "cut" || selected.kind === "effect") && node.dataset.kind === selected.kind && node.dataset.id === selected.target_id;
      node.classList.toggle("is-selected", active);
      node.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function renderTimeline() {
    renderRuler();
    const cuts = $("cutTrack"); const effects = $("effectTrack");
    cuts.replaceChildren(); effects.replaceChildren();
    for (const cut of S.data.manifest.cuts) {
      const left = S.duration > 0 ? (cut.start / S.duration) * 100 : 0;
      const width = S.duration > 0 ? ((cut.end - cut.start) / S.duration) * 100 : 0;
      const index = S.data.manifest.cuts.indexOf(cut);
      const button = h("button", {
        type: "button", class: `timeline-segment cut-segment tone-${index % 4}`, "aria-pressed": "false",
        "aria-label": `Comment on cut ${pad2(index + 1)}: ${cut.label}, ${mmss(cut.start)} to ${mmss(cut.end)}`,
        title: `${cut.label} · ${rangeText(cut.start, cut.end)}${cut.source ? ` · ${cut.source}` : ""}`,
        dataset: { kind: "cut", id: cut.id }, style: { left: `${left}%`, width: `${width}%` },
        onclick: (event) => { event.stopPropagation(); selectAnchor("cut", cut.id); },
      }, h("span", { class: "seg-index" }, pad2(index + 1)), h("span", { class: "seg-label" }, cut.label));
      cuts.append(button);
    }
    if (!S.data.manifest.cuts.length) cuts.append(h("div", { class: "track-empty" }, "No cuts named in this manifest."));
    const laneEnds = []; const laneById = new Map();
    for (const effect of [...S.data.manifest.effects].sort((a, b) => a.start - b.start || a.end - b.end)) {
      let lane = laneEnds.findIndex((end) => end <= effect.start + 0.0001);
      if (lane < 0) { lane = laneEnds.length; laneEnds.push(effect.end); } else laneEnds[lane] = effect.end;
      laneById.set(effect.id, lane);
    }
    const laneCount = Math.max(1, laneEnds.length);
    const pinTop = 104 + laneCount * 25 + 8;
    timelineEl.style.height = `${pinTop + 28 + 6}px`;
    $("pinLane").style.top = `${pinTop}px`;
    for (const effect of S.data.manifest.effects) {
      const left = S.duration > 0 ? (effect.start / S.duration) * 100 : 0;
      const width = S.duration > 0 ? ((effect.end - effect.start) / S.duration) * 100 : 0;
      const lane = laneById.get(effect.id) || 0;
      const button = h("button", {
        type: "button", class: `timeline-segment effect-segment kind-${effect.kind}${width < 4.5 ? " is-tiny" : ""}`, "aria-pressed": "false",
        "aria-label": `Comment on ${effectLabel(effect.kind).toLowerCase()} effect: ${effect.label}, ${mmss(effect.start)} to ${mmss(effect.end)}`,
        title: `${effectLabel(effect.kind)} · ${effect.label} · ${rangeText(effect.start, effect.end)}`,
        dataset: { kind: "effect", id: effect.id }, style: { left: `${left}%`, width: `${width}%`, top: `${3 + lane * 25}px` },
        onclick: (event) => { event.stopPropagation(); selectAnchor("effect", effect.id); },
      }, h("span", { class: "seg-label" }, effect.label));
      effects.append(button);
    }
    if (!S.data.manifest.effects.length) effects.append(h("div", { class: "track-empty" }, "No named effects or sound cues in this pass."));
    updateSelectionUI();
    updatePlayhead();
  }

  function renderLedgers() {
    const cutList = $("cutList"); const effectList = $("effectList");
    cutList.replaceChildren(); effectList.replaceChildren();
    $("cutCount").textContent = String(S.data.manifest.cuts.length);
    $("effectCount").textContent = String(S.data.manifest.effects.length);
    S.data.manifest.cuts.forEach((cut, index) => {
      const meta = `${rangeText(cut.start, cut.end)}${cut.source ? ` · ${cut.source}` : ""}`;
      cutList.append(h("button", { type: "button", class: "ledger-item", "aria-pressed": "false", dataset: { kind: "cut", id: cut.id }, onclick: () => selectAnchor("cut", cut.id) },
        h("span", { class: "ledger-num" }, pad2(index + 1)), h("span", { class: "ledger-title" }, cut.label), h("span", { class: "ledger-meta" }, meta), h("span", { class: "ledger-mark" }, "Pin note →")));
    });
    if (!S.data.manifest.cuts.length) cutList.append(h("div", { class: "ledger-empty" }, "Publish a timeline manifest to map the cuts."));
    for (const effect of S.data.manifest.effects) {
      let meta = `${effectLabel(effect.kind)} · ${rangeText(effect.start, effect.end)}`;
      if (effect.target_id) { const target = findCut(effect.target_id); if (target) meta += ` · on ${target.label}`; }
      effectList.append(h("button", { type: "button", class: "ledger-item", "aria-pressed": "false", dataset: { kind: "effect", id: effect.id }, onclick: () => selectAnchor("effect", effect.id) },
        h("span", { class: "ledger-num" }, "◆"), h("span", { class: "ledger-title" }, effect.label), h("span", { class: "ledger-meta" }, meta), h("span", { class: "ledger-mark" }, "Pin note →")));
    }
    if (!S.data.manifest.effects.length) effectList.append(h("div", { class: "ledger-empty" }, "No titles, captions, sound or grade cues named yet."));
    updateSelectionUI();
  }

  function topLevelComments() { return S.comments.filter((comment) => !comment.parent_id); }
  function repliesFor(id) { return S.comments.filter((comment) => comment.parent_id === id); }
  function commentCounts() {
    const tops = topLevelComments();
    const open = tops.filter((comment) => comment.status === "open").length;
    return { all: tops.length, open, resolved: tops.length - open };
  }

  function updateCounts() {
    const counts = commentCounts();
    $("openCount").textContent = `${counts.open} open`;
    $("countAll").textContent = String(counts.all);
    $("countOpen").textContent = String(counts.open);
    $("countResolved").textContent = String(counts.resolved);
    if (S.data) {
      const currentOpen = topLevelComments().filter((comment) => comment.version === S.data.current_version && comment.status === "open").length;
      if (currentVersionIsLatest()) $("statusSummary").textContent = currentOpen ? `Latest cut · ${currentOpen} open note${currentOpen === 1 ? "" : "s"}` : "Latest cut · awaiting your notes";
    }
  }

  function renderPins() {
    const lane = $("pinLane"); lane.replaceChildren();
    if (!S.data || S.duration <= 0) return;
    const tops = topLevelComments(); const collisions = new Map();
    tops.forEach((comment, index) => {
      if (comment.version !== S.data.version) return;
      const anchor = comment.anchor || {};
      const start = Number(anchor.start) || 0;
      const groupKey = start.toFixed(2); const stack = collisions.get(groupKey) || 0; collisions.set(groupKey, stack + 1);
      const left = clamp((start / S.duration) * 100, 1.2, 98.8);
      const pin = h("button", { type: "button", class: `pin is-${comment.status}`, style: { left: `${left}%`, marginLeft: stack ? `${stack * 19}px` : "0px" }, title: `Note ${index + 1}: ${comment.body.slice(0, 90)}`, "aria-label": `Jump to note ${index + 1} by ${comment.author === "user" ? "you" : "editor"}: ${comment.body.slice(0, 80)}`, onclick: (event) => { event.stopPropagation(); jumpToThread(comment.id); } }, String(index + 1));
      lane.append(pin);
    });
  }

  function anchorChipText(anchor) {
    const kind = anchor.kind || "general";
    if (kind === "cut") {
      const cut = findCut(anchor.target_id);
      return `Cut ${cutNumber(anchor.target_id)} · ${cut ? cut.label : anchor.label || anchor.target_id} · ${rangeText(anchor.start, anchor.end)}`;
    }
    if (kind === "effect") {
      const effect = findEffect(anchor.target_id);
      const label = effect ? effect.label : anchor.label || anchor.target_id;
      return `${effect ? effectLabel(effect.kind) : "Effect"} · ${label} · ${rangeText(anchor.start, anchor.end)}`;
    }
    if (kind === "general") return "Whole cut";
    return `At ${rangeText(anchor.start, anchor.end)}`;
  }

  function updateFilterButtons() {
    document.querySelectorAll(".filter-btn").forEach((button) => {
      const active = button.dataset.filter === S.filter;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", active ? "true" : "false");
    });
  }

  function replyNode(reply) {
    const isEditor = reply.author === "editor";
    return h("div", { class: "reply" }, h("div", { class: "thread-head" },
      h("span", { class: `avatar ${isEditor ? "editor" : ""}`, "aria-hidden": "true" }, isEditor ? "ED" : "YOU"),
      h("span", { class: "thread-author" }, isEditor ? "Editor" : "You"),
      h("span", { class: "thread-time" }, dateLabel(reply.created_at))),
      h("p", { class: "comment-body" }, reply.body));
  }

  function threadNode(comment, pinNumber) {
    const anchor = comment.anchor || { kind: "general", start: 0, end: 0 };
    const replies = repliesFor(comment.id);
    const authorName = comment.author === "editor" ? "Editor" : "You";
    const card = h("article", { class: `thread${comment.outdated ? " is-outdated" : ""}${S.highlightId === comment.id ? " is-highlight" : ""}`, dataset: { threadId: comment.id }, "aria-label": `Note ${pinNumber} on ${anchorChipText(anchor)}` });
    const badge = comment.outdated ? h("span", { class: "outdated-tag" }, `earlier cut · v${pad2(comment.version)}`) : null;
    card.append(h("div", { class: "thread-head" },
      h("span", { class: `avatar ${comment.author === "editor" ? "editor" : ""}`, "aria-hidden": "true" }, comment.author === "editor" ? "ED" : "YOU"),
      h("span", { class: "thread-author" }, authorName, badge),
      h("span", { class: "thread-time" }, dateLabel(comment.updated_at || comment.created_at)),
      h("span", { class: `status-tag ${comment.status}` }, STATUS_LABELS[comment.status] || comment.status)));
    card.append(h("button", { type: "button", class: "anchor-link", title: "Jump the player to this note's anchor", onclick: () => jumpToAnchor(anchor) }, h("span", { class: "anchor-arrow", "aria-hidden": "true" }, "↳"), `#${pinNumber} · ${anchorChipText(anchor)}`));
    if (S.editingId === comment.id) {
      const editArea = h("textarea", { class: "edit-area", "aria-label": "Edit your note", maxlength: "4000" }); editArea.value = comment.body;
      const save = h("button", { type: "button", class: "mini-btn resolve", onclick: () => saveEdit(comment.id, editArea.value) }, "Save note");
      const cancel = h("button", { type: "button", class: "mini-btn", onclick: () => { S.editingId = null; renderComments(); } }, "Cancel");
      card.append(editArea, h("div", { class: "thread-actions" }, save, cancel));
      window.setTimeout(() => { editArea.focus(); editArea.setSelectionRange(editArea.value.length, editArea.value.length); }, 0);
    } else {
      card.append(h("p", { class: "comment-body" }, comment.body));
    }
    if (comment.resolution_note) card.append(h("p", { class: "resolution-note" }, h("span", {}, comment.status === "wontfix" ? "Why it stays as is" : "Editor's fix"), comment.resolution_note));
    if (replies.length) card.append(h("div", { class: "replies" }, replies.map(replyNode)));
    if (S.editingId !== comment.id) {
      const actions = h("div", { class: "thread-actions" });
      if (comment.status === "open") actions.append(h("button", { type: "button", class: "mini-btn resolve", onclick: () => setThreadStatus(comment.id, "resolved") }, "Mark resolved"));
      else actions.append(h("button", { type: "button", class: "mini-btn", onclick: () => setThreadStatus(comment.id, "open") }, "Reopen"));
      if (comment.author === "user") actions.append(h("button", { type: "button", class: "mini-btn", onclick: () => startEdit(comment.id) }, "Edit"));
      card.append(actions);
    }
    return card;
  }

  function renderComments() {
    if (S.editingId) return;
    updateCounts(); updateFilterButtons();
    const list = commentsList; list.replaceChildren();
    if (!S.data) return;
    const allTops = topLevelComments();
    const pinIndex = new Map(allTops.map((comment, index) => [comment.id, index + 1]));
    const passesFilter = (comment) => S.filter === "all" || (S.filter === "open" ? comment.status === "open" : comment.status !== "open");
    const filtered = allTops.filter(passesFilter);
    const here = filtered.filter((comment) => comment.version === S.data.version);
    const earlier = filtered.filter((comment) => comment.version !== S.data.version);
    const appendThreads = (rows) => { for (const comment of rows) list.append(threadNode(comment, pinIndex.get(comment.id))); };
    appendThreads(here);
    if (earlier.length) {
      list.append(h("div", { class: "history-head" }, `Earlier cuts · ${earlier.length}`));
      list.append(h("p", { class: "history-note" }, "These notes stay with the version they were written on. They are not silently moved onto this render."));
      appendThreads(earlier);
    }
    if (!here.length && !earlier.length) {
      let title = "The cut is waiting for its first note."; let copy = "Play it through. When something pulls you out — a cut that lands late, a title that hugs the edge, a beat that needs air — point at it and write what you see.";
      if (S.filter === "open" && allTops.some((comment) => comment.status !== "open")) { title = "No open notes on this pass."; copy = "Every note here has been resolved or closed. Switch to All to revisit the history."; }
      if (S.filter === "resolved") { title = "Nothing closed yet."; copy = "Resolved and won't-fix notes will collect here with the reason recorded."; }
      list.append(h("div", { class: "empty-state" }, h("div", { class: "empty-glyph", "aria-hidden": "true" }, "“"), h("h3", {}, title), h("p", {}, copy)));
    }
    for (const pin of document.querySelectorAll(".pin")) pin.classList.toggle("is-resolved", pin.classList.contains("is-resolved"));
  }

  function jumpToAnchor(anchor) {
    if (!anchor) return;
    pauseVideo();
    seekTo(Number(anchor.start) || 0, false);
  }

  function jumpToThread(id) {
    if (!S.data) return;
    const comment = S.comments.find((row) => row.id === id);
    if (!comment) return;
    S.filter = "all"; S.highlightId = id;
    renderComments();
    jumpToAnchor(comment.anchor);
    const card = commentsList.querySelector(`[data-thread-id="${id}"]`);
    if (card) card.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth", block: "nearest" });
    window.setTimeout(() => { S.highlightId = null; const old = commentsList.querySelector(`[data-thread-id="${id}"]`); if (old) old.classList.remove("is-highlight"); }, 1700);
  }

  async function setThreadStatus(id, status) {
    try {
      const result = await api(`/api/comments/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ status }) });
      replaceComment(result.comment); showToast(status === "resolved" ? "Note marked resolved." : "Note reopened.");
    } catch (error) { handleActionError(error); }
  }

  function startEdit(id) { S.editingId = id; renderComments(); }

  async function saveEdit(id, value) {
    const body = value.trim();
    if (!body) { showToast("A note cannot be empty.", "error"); return; }
    try {
      const result = await api(`/api/comments/${encodeURIComponent(id)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ body }) });
      S.editingId = null; replaceComment(result.comment); showToast("Note updated.");
    } catch (error) { handleActionError(error); }
  }

  function replaceComment(updated) {
    if (!updated || !updated.id) return;
    const index = S.comments.findIndex((row) => row.id === updated.id);
    if (index >= 0) S.comments[index] = updated; else S.comments.push(updated);
    renderPins(); updateCounts();
    if (!S.editingId) renderComments();
  }

  function handleActionError(error) {
    if (error && error.network) { setOnline(false); showToast("Could not reach the preview server. Nothing was changed.", "error"); return; }
    showToast(error.message || "The change could not be saved.", "error");
  }

  function updateAnchorUI() {
    const badge = $("anchorBadge"); const target = $("anchorTarget"); const hint = $("composerHint");
    badge.classList.remove("kind-moment", "kind-cut", "kind-effect", "kind-locked");
    if (!S.data) { badge.textContent = "Loading…"; target.textContent = "Waiting for the screening…"; return setComposerState(); }
    if (!currentVersionIsLatest()) {
      badge.classList.add("kind-locked"); badge.textContent = `Earlier cut · v${pad2(S.data.version)}`;
      target.textContent = `Switch to the latest cut (v${pad2(S.data.current_version)}) to pin a note. History stays readable.`;
      return setComposerState();
    }
    const anchor = S.selectedAnchor;
    if (anchor.kind === "cut" || anchor.kind === "effect") {
      const effect = anchor.kind === "effect" ? findEffect(anchor.target_id) : null;
      const cut = anchor.kind === "cut" ? findCut(anchor.target_id) : null;
      badge.classList.add(`kind-${anchor.kind}`);
      badge.textContent = anchor.kind === "cut" ? `Cut ${cutNumber(anchor.target_id)} · ${cut ? cut.label : ""}` : `Effect · ${effect ? effect.label : ""}`;
      if (anchor.kind === "cut" && cut) target.textContent = `Pinned to cut ${cutNumber(cut.id)} · ${cut.label} · ${rangeText(cut.start, cut.end)}${cut.source ? ` · ${cut.source}` : ""}`;
      else if (effect) target.textContent = `Pinned to ${effectLabel(effect.kind).toLowerCase()} effect · ${effect.label} · ${rangeText(effect.start, effect.end)}`;
    } else {
      const time = clamp(Number(anchor.start) || 0, 0, S.duration);
      badge.classList.add("kind-moment"); badge.textContent = `At playhead · ${mmss(time)}`;
      target.textContent = "Floating note · follows your playhead until you pin it";
    }
    setComposerState();
  }

  function setComposerState() {
    if (!S.data) return;
    const readOnly = !currentVersionIsLatest(); const offline = !S.online;
    composer.classList.toggle("is-locked", readOnly); composer.classList.toggle("is-offline", offline);
    bodyInput.disabled = offline || readOnly;
    $("sendButton").disabled = offline || readOnly || S.submitting || !bodyInput.value.trim();
    $("sendLabel").textContent = S.submitting ? "Pinning…" : "Pin note";
    const hint = $("composerHint");
    if (offline) hint.textContent = "Offline · draft kept safe here";
    else if (readOnly) hint.textContent = "Viewing history · new notes go on the latest cut";
    else hint.textContent = "⌘↵ / Ctrl↵ to pin";
    bodyInput.placeholder = offline ? "Preview server offline — your draft is safe here." : readOnly ? "Earlier cut — switch to the latest version to add a note." : DEFAULT_PLACEHOLDER;
  }

  function setComposerError(message) {
    const node = $("composerError"); node.hidden = !message; node.textContent = message || "";
  }

  function buildAnchor() {
    const anchor = S.selectedAnchor;
    if (anchor.kind === "cut" || anchor.kind === "effect") return { kind: anchor.kind, target_id: anchor.target_id };
    const time = clamp(Number(video.currentTime) || 0, 0, S.duration);
    return { kind: "moment", start: time, end: time, frame: Math.round(time * S.fps) };
  }

  async function submitComment(event) {
    event.preventDefault();
    if (S.submitting) return;
    setComposerError("");
    if (!S.online) { setComposerError("Cannot save while the preview server is unreachable. Your note is still in the box."); return; }
    if (!currentVersionIsLatest()) { setComposerError("Switch to the latest cut to pin a new note."); return; }
    const body = bodyInput.value.trim();
    if (!body) { setComposerError("Write what should change before pinning the note."); bodyInput.focus(); return; }
    S.submitting = true; setComposerState();
    try {
      const result = await api("/api/comments", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ version: S.data.version, body, anchor: buildAnchor() }) });
      S.comments.push(result.comment);
      const label = anchorChipText(result.comment.anchor);
      bodyInput.value = "";
      if (S.filter === "resolved") S.filter = "all";
      S.selectedAnchor = { kind: "moment", start: clamp(Number(video.currentTime) || 0, 0, S.duration), end: clamp(Number(video.currentTime) || 0, 0, S.duration) };
      S.submitting = false;
      setOnline(true); renderPins(); renderComments(); updateSelectionUI(); updateAnchorUI();
      showToast(`Note pinned · ${label}`);
      bodyInput.focus({ preventScroll: true });
    } catch (error) {
      S.submitting = false;
      if (error.network) { setOnline(false); setComposerError("The preview server went offline. Your draft is still here — try again when it returns."); }
      else setComposerError(error.message || "The note could not be saved.");
      setComposerState();
    }
  }

  function pauseVideo() { if (!video.paused) video.pause(); }

  function seekTo(seconds, pauseFirst = true) {
    if (pauseFirst) pauseVideo();
    const time = clamp(Number(seconds) || 0, 0, Math.max(0, S.duration));
    try {
      if (video.readyState >= 1) { video.currentTime = time; S.pendingSeek = null; } else S.pendingSeek = time;
    } catch (error) { S.pendingSeek = time; }
    updatePlayhead();
  }

  function togglePlay() {
    if (!S.data || !video.getAttribute("src")) return;
    if (video.paused || video.ended) {
      const attempt = video.play();
      if (attempt && typeof attempt.catch === "function") attempt.catch(() => showToast("Playback could not start. Press play again or check the render.", "error"));
    } else video.pause();
  }

  function stepFrames(frames) {
    pauseVideo();
    const currentFrame = Math.round((Number(video.currentTime) || 0) * S.fps);
    seekTo((currentFrame + frames) / S.fps, false);
  }

  function navigateCut(direction) {
    if (!S.data) return; pauseVideo();
    const cuts = S.data.manifest.cuts; const now = Number(video.currentTime) || 0;
    let target = null;
    if (direction > 0) target = cuts.find((cut) => cut.start > now + 0.04) || null;
    else target = [...cuts].reverse().find((cut) => cut.start < now - 0.04) || null;
    if (target) { seekTo(target.start, false); if (S.selectedAnchor.kind === "moment") updateAnchorUI(); }
  }

  function updateMutedState() {
    const muted = video.muted || video.volume === 0;
    document.body.dataset.muted = muted ? "true" : "false";
    $("muteButton").setAttribute("aria-label", muted ? "Unmute" : "Mute");
  }

  function toggleMute() {
    video.muted = !video.muted; if (!video.muted && video.volume === 0) { video.volume = 0.5; $("volumeRange").value = "50"; } updateMutedState();
  }

  async function toggleFullscreen() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (videoFrame.requestFullscreen) await videoFrame.requestFullscreen();
      else showToast("Fullscreen is not available in this browser.", "error");
    } catch (error) { showToast("Fullscreen is not available in this browser.", "error"); }
  }

  function setupManifest(data) {
    const manifest = data.manifest;
    S.loadedVersion = data.version; S.duration = Number(manifest.duration) || 0; S.fps = Number(manifest.fps) || 30;
    S.selectedAnchor = { kind: "moment", start: 0, end: 0 }; S.editingId = null; S.pendingSeek = null; S.raf = null;
    const portrait = Number(manifest.height) >= Number(manifest.width);
    videoFrame.classList.toggle("is-portrait", portrait); videoFrame.classList.toggle("is-landscape", !portrait);
    videoFrame.style.aspectRatio = `${manifest.width} / ${manifest.height}`;
    videoFrame.classList.remove("is-ready"); viewport.classList.remove("is-ready", "has-error");
    $("placeholderText").textContent = "Threading the projector…";
    video.pause(); video.removeAttribute("src"); video.load();
    video.src = `${manifest.video_url}?v=${encodeURIComponent(data.version)}`; video.load();
    $("videoFrame").classList.remove("is-ready");
    $("projectTitle").textContent = data.title || data.project;
    $("versionTag").textContent = `CUT ${pad2(data.version)} · ${currentVersionIsLatest() ? "CURRENT" : "ARCHIVE"}`;
    if (!currentVersionIsLatest()) $("statusSummary").textContent = `Earlier cut · latest is Cut ${pad2(data.current_version)}`;
    $("totalTC").textContent = timecode(S.duration);
    $("currentTC").textContent = timecode(0);
    document.body.dataset.playing = "false";
    renderVersions(); renderTimeline(); renderLedgers(); renderPins(); renderComments(); updateAnchorUI(); updateSelectionUI();
  }

  function applyState(data) {
    const versionChanged = !S.data || S.data.version !== data.version || S.loadedVersion !== data.version;
    S.data = data; S.comments = Array.isArray(data.comments) ? data.comments : [];
    S.pollMs = Number(data.poll_interval_ms) || 1500;
    updateCounts(); renderVersions();
    if (versionChanged) { setupManifest(data); return; }
    renderPins(); if (!S.editingId) renderComments(); else updateFilterButtons();
    updateAnchorUI();
  }

  async function refreshState() {
    if (S.connecting) return;
    S.connecting = true;
    try {
      const version = S.data ? S.data.version : null;
      const data = await api(version ? `/api/state?version=${encodeURIComponent(version)}` : "/api/state");
      applyState(data); setOnline(true);
    } catch (error) {
      if (!S.data) { $("projectTitle").textContent = "Preview unavailable"; $("placeholderText").textContent = "The local preview server did not answer. Waiting for it to return…"; viewport.classList.add("has-error"); }
      setOnline(false);
    } finally { S.connecting = false; }
  }

  function schedulePoll() {
    window.clearTimeout(S.pollTimer);
    S.pollTimer = window.setTimeout(async () => { if (!document.hidden || !S.data) await refreshState(); schedulePoll(); }, S.pollMs);
  }

  async function chooseVersion(version) {
    if (!S.data || version === S.data.version) return;
    S.editingId = null; setComposerError("");
    try {
      const data = await api(`/api/state?version=${encodeURIComponent(version)}`);
      applyState(data); setOnline(true);
      const url = new URL(window.location.href); url.searchParams.set("version", String(version)); window.history.replaceState(null, "", url);
    } catch (error) { handleActionError(error); renderVersions(); }
  }

  function bindVideoEvents() {
    video.addEventListener("click", togglePlay);
    $("bigPlay").addEventListener("click", (event) => { event.stopPropagation(); togglePlay(); });
    $("playButton").addEventListener("click", togglePlay);
    $("prevCut").addEventListener("click", () => navigateCut(-1));
    $("nextCut").addEventListener("click", () => navigateCut(1));
    $("muteButton").addEventListener("click", toggleMute);
    $("fullscreenButton").addEventListener("click", toggleFullscreen);
    $("volumeRange").addEventListener("input", (event) => { const value = Number(event.target.value); video.volume = value / 100; if (value > 0) video.muted = false; updateMutedState(); });
    video.addEventListener("loadedmetadata", () => {
      viewport.classList.remove("has-error"); $("totalTC").textContent = timecode(S.duration);
      if (S.pendingSeek !== null) { const wanted = S.pendingSeek; S.pendingSeek = null; try { video.currentTime = clamp(wanted, 0, S.duration); } catch (error) { /* seeking will retry on canplay */ } }
      updatePlayhead();
    });
    video.addEventListener("loadeddata", () => { videoFrame.classList.add("is-ready"); viewport.classList.add("is-ready"); viewport.classList.remove("has-error"); updatePlayhead(); });
    video.addEventListener("canplay", () => { if (S.pendingSeek !== null) { const wanted = S.pendingSeek; S.pendingSeek = null; try { video.currentTime = clamp(wanted, 0, S.duration); } catch (error) { /* displayed state still honest */ } } });
    video.addEventListener("error", () => { viewport.classList.add("has-error"); viewport.classList.remove("is-ready"); videoFrame.classList.remove("is-ready"); $("placeholderText").textContent = "This render could not be loaded. Check the exported review video and publish again."; });
    video.addEventListener("play", updatePlayingState); video.addEventListener("pause", updatePlayingState); video.addEventListener("ended", updatePlayingState);
    video.addEventListener("timeupdate", updatePlayhead); video.addEventListener("seeked", updatePlayhead); updatePlayingState(); updateMutedState();
  }

  function bindUiEvents() {
    versionSelect.addEventListener("change", () => chooseVersion(Number(versionSelect.value)));
    timelineEl.addEventListener("click", (event) => {
      if (event.target.closest("button")) return; if (!S.data || S.duration <= 0) return;
      const rect = timelineEl.getBoundingClientRect(); const usable = rect.width - 24; if (usable <= 0) return;
      const ratio = clamp((event.clientX - rect.left - 12) / usable, 0, 1);
      pauseVideo(); seekTo(ratio * S.duration, false); S.selectedAnchor = { kind: "moment", start: ratio * S.duration, end: ratio * S.duration }; updateSelectionUI(); updateAnchorUI();
    });
    $("momentButton").addEventListener("click", () => selectAnchor("moment", null, { focus: true }));
    document.querySelectorAll(".filter-btn").forEach((button) => button.addEventListener("click", () => { if (S.editingId) return; S.filter = button.dataset.filter; renderComments(); }));
    composer.addEventListener("submit", submitComment);
    bodyInput.addEventListener("input", () => { setComposerError(""); setComposerState(); });
    bodyInput.addEventListener("keydown", (event) => { if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) { event.preventDefault(); composer.requestSubmit(); } else if (event.key === "Escape") bodyInput.blur(); });
    document.addEventListener("keydown", (event) => {
      const target = event.target; const typing = target && target.closest && target.closest("input, textarea, select, [contenteditable=true]");
      if (typing) return;
      if (event.code === "Space") { event.preventDefault(); togglePlay(); }
      else if (event.key === "ArrowLeft" || event.key === "ArrowRight") { event.preventDefault(); const direction = event.key === "ArrowLeft" ? -1 : 1; stepFrames(direction * (event.shiftKey ? Math.max(1, Math.round(S.fps)) : 1)); }
      else if (event.key.toLowerCase() === "c") { event.preventDefault(); selectAnchor("moment", null, { focus: true }); }
      else if (event.key === "[") { event.preventDefault(); navigateCut(-1); }
      else if (event.key === "]") { event.preventDefault(); navigateCut(1); }
      else if (event.key.toLowerCase() === "m") { event.preventDefault(); toggleMute(); }
    });
    window.addEventListener("resize", updatePlayhead);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshState(); });
  }

  async function boot() {
    bindVideoEvents(); bindUiEvents();
    const requested = new URLSearchParams(window.location.search).get("version");
    try {
      const data = await api(requested ? `/api/state?version=${encodeURIComponent(requested)}` : "/api/state");
      setOnline(true); applyState(data);
    } catch (error) {
      $("projectTitle").textContent = "Preview unavailable"; viewport.classList.add("has-error"); $("placeholderText").textContent = "The local preview server did not answer. Waiting for it to return…";
      setOnline(false);
    }
    schedulePoll();
  }

  boot();
})();
