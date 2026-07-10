const goalInput = document.querySelector("#goalInput");
const startButton = document.querySelector("#startButton");
const timeline = document.querySelector("#activityTimeline");
const matchState = document.querySelector("#matchState");
const finalResult = document.querySelector("#finalResult");
const liveLogs = document.querySelector("#liveLogs");
const bedrockLog = document.querySelector("#bedrockLog");
const runStatus = document.querySelector("#runStatus");
const monitoringStatus = document.querySelector("#monitoringStatus");
const chatThread = document.querySelector("#chatThread");
const chatActions = document.querySelector("#chatActions");
const threadList = document.querySelector("#threadList");
const threadTitle = document.querySelector("#threadTitle");
const threadSubtitle = document.querySelector("#threadSubtitle");
const goalComposer = document.querySelector("#goalComposer");
const threadDialog = document.querySelector("#threadDialog");
const monitorTabs = document.querySelectorAll(".monitor-tab");
const monitorWindows = document.querySelectorAll(".monitor-window");

let pollTimer = null;
let currentMatchId = null;
let currentSession = null;
let activeThreadId = "footy";
let isThreadDialogOpen = false;
const readCounts = {};
const threadDrafts = {};
let readActivityCount = 0;

const threads = [
  {
    id: "footy",
    name: "FootyAgent",
    subtitle: "Main organizer thread",
    kind: "main",
    status: "AI organizer",
    messages: [
      {
        from: "agent",
        author: "FootyAgent",
        text: "Tell me the match goal. If anything important is missing, I will ask here before agents start.",
      },
    ],
  },
  {
    id: "player-marko",
    entityId: "player-001",
    name: "Marko",
    subtitle: "Player availability",
    kind: "player",
    status: "Awaiting reply",
    quickReplies: ["Yes, but only after 20:00", "No, injured", "Maybe, depends on work"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "Can you play next Friday after 21:00?" },
    ],
  },
  {
    id: "player-stefan",
    entityId: "player-002",
    name: "Stefan",
    subtitle: "Player availability",
    kind: "player",
    status: "Awaiting reply",
    quickReplies: ["Yes", "Yes and I can bring one friend", "No"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "Are you available for the match?" },
    ],
  },
  {
    id: "player-milan",
    entityId: "player-011",
    name: "Milan",
    subtitle: "Reserve player",
    kind: "player",
    status: "Reserve pool",
    quickReplies: ["YES, can play after 20:00", "Maybe if you need one more", "No"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "We may need reserves. Can you join if the match goes ahead?" },
    ],
  },
  {
    id: "venue-arena",
    entityId: "venue-001",
    name: "Berlin Sports Arena",
    subtitle: "Venue inquiry",
    kind: "venue",
    status: "Checking slots",
    quickReplies: ["We have Friday 20:00 for EUR 96", "No slot after 21:00", "We can offer 21:30 for EUR 120"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "Do you have an indoor 6v6 slot next Friday after 21:00 within EUR 8 per player?" },
    ],
  },
  {
    id: "venue-kreuzberg",
    entityId: "venue-002",
    name: "Kreuzberg Pitch",
    subtitle: "Venue inquiry",
    kind: "venue",
    status: "Checking slots",
    quickReplies: ["Outdoor 5v5 is free at 21:30", "Only 19:30 is available", "Price is EUR 7 per player"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "Can you host a late match next Friday?" },
    ],
  },
  {
    id: "venue-nightowl",
    entityId: "venue-nightowl",
    name: "NightOwl Dome",
    subtitle: "Venue inquiry",
    kind: "venue",
    status: "Mock lead",
    quickReplies: ["Indoor 6v6 available at 22:00", "EUR 9 per player", "We need confirmation by 18:00"],
    messages: [
      { from: "agent", author: "FootyAgent", text: "You are a new venue lead. What late slots can you offer?" },
    ],
  },
];

goalComposer.addEventListener("submit", handleComposerSubmit);
goalInput.addEventListener("input", captureMainDraft);
chatActions.addEventListener("submit", submitClarifications);
chatActions.addEventListener("submit", submitMockThreadReply);
chatActions.addEventListener("click", useQuickReply);
chatActions.addEventListener("click", handleVenueChoiceClick);
chatActions.addEventListener("input", captureActionDraft);
threadList.addEventListener("click", switchThread);
threadList.addEventListener("click", handleBulkReplyClick);
threadList.addEventListener("click", handleReminderClick);
threadDialog.addEventListener("click", handleThreadDialogClick);
document.addEventListener("keydown", handleThreadDialogKeydown);
monitorTabs.forEach((tab) => tab.addEventListener("click", switchMonitorWindow));

threads.forEach((thread) => {
  readCounts[thread.id] = incomingMessageCount(thread);
});
readActivityCount = 0;
renderThreadList();

function handleComposerSubmit(event) {
  event.preventDefault();
  if (!goalInput.value.trim()) {
    return;
  }
  threadDrafts.footy = goalInput.value;
  startDemo();
}

function captureMainDraft() {
  threadDrafts.footy = goalInput.value;
}

function captureActionDraft(event) {
  if (!event.target.matches("textarea[name='replyText']")) {
    return;
  }
  const form = event.target.closest(".mock-reply-form");
  if (form?.dataset.threadId) {
    threadDrafts[form.dataset.threadId] = event.target.value;
  }
}

function captureVisibleDraft() {
  if (activeThreadId === "footy") {
    threadDrafts.footy = goalInput.value;
    return;
  }
  const input = chatActions.querySelector(".mock-reply-form textarea[name='replyText']");
  if (input) {
    threadDrafts[activeThreadId] = input.value;
  }
}

function getComposerFocusState() {
  const active = document.activeElement;
  if (active === goalInput) {
    return {
      kind: "main",
      start: goalInput.selectionStart,
      end: goalInput.selectionEnd,
    };
  }
  if (active?.matches?.("#chatActions textarea, #chatActions input, #chatActions select")) {
    const form = active.closest("form");
    return {
      kind: "action",
      threadId: form?.dataset.threadId || activeThreadId,
      fieldName: active.name || "",
      tagName: active.tagName,
      start: typeof active.selectionStart === "number" ? active.selectionStart : null,
      end: typeof active.selectionEnd === "number" ? active.selectionEnd : null,
    };
  }
  return null;
}

function restoreComposerFocus(focusState) {
  if (!focusState) {
    return;
  }
  let target = null;
  if (focusState.kind === "main" && !goalComposer.hidden) {
    target = goalInput;
  } else if (focusState.kind === "action" && focusState.threadId === activeThreadId) {
    const fieldSelector = focusState.fieldName
      ? `${focusState.tagName.toLowerCase()}[name="${cssEscape(focusState.fieldName)}"]`
      : focusState.tagName.toLowerCase();
    target = chatActions.querySelector(fieldSelector);
  }
  if (!target) {
    return;
  }
  target.focus();
  if (typeof target.setSelectionRange === "function" && focusState.start !== null && focusState.end !== null) {
    target.setSelectionRange(focusState.start, focusState.end);
  }
}

function cssEscape(value) {
  if (window.CSS?.escape) {
    return CSS.escape(value);
  }
  return String(value).replace(/["\\]/g, "\\$&");
}

async function startDemo() {
  if (pollTimer) {
    clearInterval(pollTimer);
  }

  setLoading(true);
  resetRunView();

  try {
    const response = await fetch("/api/matches/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ goal: goalInput.value }),
    });
    const session = await response.json();
    currentMatchId = session.id;
    currentSession = session;
    renderSession(session);
    if (isWaitingForHuman(session.status)) {
      setLoading(false);
      return;
    }
    pollTimer = setInterval(fetchCurrentMatch, 750);
  } catch (error) {
    showUiError(error.message);
  }
}

async function fetchCurrentMatch() {
  if (!currentMatchId) {
    return;
  }

  try {
    const response = await fetch(`/api/matches/${currentMatchId}`);
    const session = await response.json();
    currentSession = session;
    renderSession(session);

    if (["CONFIRMED", "ERROR", "NEEDS_VENUE"].includes(session.status) || isWaitingForHuman(session.status)) {
      clearInterval(pollTimer);
      pollTimer = null;
      setLoading(false);
    }
  } catch (error) {
    showUiError(error.message);
  }
}

function setLoading(isLoading) {
  startButton.disabled = isLoading;
  startButton.textContent = isLoading ? "Working…" : "Send";
}

function renderSession(session) {
  // An endpoint can return an error object ({error, message}) instead of a match
  // (e.g. Bedrock 502, unknown venue, match not found) — surface it, don't crash.
  if (!session || typeof session.goal !== "string" || !session.id) {
    const reason = (session && (session.message || session.error)) || "Unexpected response from the server.";
    if (pollTimer) {
      clearInterval(pollTimer);
      pollTimer = null;
    }
    setLoading(false);
    showUiError(reason);
    return;
  }
  currentSession = session;
  const focusState = isThreadDialogOpen ? getComposerFocusState() : null;
  if (isThreadDialogOpen) {
    captureVisibleDraft();
  }
  syncThreadsFromSession(session);
  if (isThreadDialogOpen) {
    markActiveThreadRead();
  }
  renderThreadList();
  if (isThreadDialogOpen) {
    renderActiveThread();
    restoreComposerFocus(focusState);
  }
  renderTimeline(session.activityLog);
  renderState(session);
  renderResult(session);
  renderLogs(session.activityLog);
  renderBedrockLog(session.bedrockLog);
  renderRunStatus(session.status);
}

function renderBedrockLog(entries) {
  if (!bedrockLog) {
    return;
  }
  if (!entries || !entries.length) {
    bedrockLog.textContent = "No Bedrock calls yet.";
    return;
  }
  bedrockLog.innerHTML = entries
    .map((entry) => {
      const state = entry.ok ? "ok" : "err";
      const badge = entry.ok ? "OK" : "ERROR";
      const responseText = entry.response || entry.error || "(no response)";
      return `
        <details class="bedrock-call ${state}">
          <summary>
            <span class="bedrock-badge">${badge}</span>
            <strong>#${entry.id} ${escapeHtml(entry.label)}</strong>
            <small>${escapeHtml(entry.model)}</small>
          </summary>
          <div class="bedrock-io">
            <div><span>Request →</span><pre>${escapeHtml(entry.request)}</pre></div>
            <div><span>← Response</span><pre>${escapeHtml(responseText)}</pre></div>
          </div>
        </details>
      `;
    })
    .join("");
}

function renderTimeline(events) {
  timeline.classList.remove("empty-state");
  timeline.innerHTML = events
    .map((event) => {
      const details = renderEventDetails(event.details);
      const latestClass = event.id === events.length ? "latest-event" : "";
      return `<li class="${latestClass}"><strong>[${escapeHtml(event.agent)}] ${escapeHtml(event.message)}</strong>${details}</li>`;
    })
    .join("");
  timeline.scrollTop = timeline.scrollHeight;
}

function renderState(session) {
  const venue = session.selectedVenue;
  const statusClass = statusToken(session.status);
  matchState.innerHTML = `
    <div class="state-metric state-status"><dt>Status</dt><dd><span class="status-value status-${statusClass}">${escapeHtml(statusLabel(session.status))}</span></dd></div>
    <div><dt>Format</dt><dd>${escapeHtml(session.selectedFormat || "-")}</dd></div>
    <div><dt>Confirmed</dt><dd>${session.confirmedPlayers.length} players</dd></div>
    <div><dt>Venue</dt><dd>${escapeHtml(venue?.name || "-")}</dd></div>
    <div><dt>Price</dt><dd>${venue ? `EUR ${venue.pricePerPlayer} / player` : "-"}</dd></div>
    <div><dt>Poll</dt><dd>${session.pollUrl ? "Created" : "-"}</dd></div>
  `;
}

function statusToken(status) {
  return String(status || "idle")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "") || "idle";
}

function renderResult(session) {
  if (session.status === "NEEDS_INFO") {
    finalResult.innerHTML = `<div class="empty-result">Answer FootyAgent's questions in the chat panel to continue.</div>`;
    return;
  }

  if (!session.selectedVenue || !session.teams) {
    finalResult.innerHTML = `<div class="empty-result">Agents are working. Final result appears when the match is confirmed.</div>`;
    return;
  }

  finalResult.innerHTML = `
    <div class="summary-grid">
      <div class="summary-card"><dt>Date</dt><dd>${escapeHtml(session.preferredDate)}</dd></div>
      <div class="summary-card"><dt>Time</dt><dd>After ${escapeHtml(session.preferredTimeAfter)}</dd></div>
      <div class="summary-card"><dt>Venue</dt><dd>${escapeHtml(session.selectedVenue.name)}</dd></div>
      <div class="summary-card"><dt>Format</dt><dd>${escapeHtml(session.selectedFormat)}</dd></div>
    </div>
    <div class="teams">
      ${renderTeam("blue", "Blue Team", session.teams.blueTeam, session.teams.blueAverage)}
      ${renderTeam("red", "Red Team", session.teams.redTeam, session.teams.redAverage)}
    </div>
    <p><strong>${escapeHtml(session.teams.explanation)}</strong></p>
    <div class="final-message">${escapeHtml(session.finalMessage)}</div>
  `;
}

// The FootyAgent thread shows only the conversation between the organiser and
// the agent. Individual player/venue answers and per-agent worker logs live in
// the Monitoring pane (timeline + live logs), not here.
// The organiser thread is a friendly summary, not a copy of the activity log.
// Only a few milestones become chat bubbles; the full detail lives in Monitoring.
function playerReplyBubble(event) {
  const details = event.details || {};
  return chatBubble("external", details.name || "Player", event.message);
}

function friendlyMilestone(event) {
  const message = event.message || "";
  if (event.agent === "System" && message.includes("session created")) {
    return "On it — I'm organising your match, starting with the venues.";
  }
  if (message.includes("missing details")) {
    return "I need a couple of details before I start — mind filling these in?";
  }
  if (message.includes("Contacting venues first")) {
    return "First I'm checking which venues are free — I'll bring you options to choose from.";
  }
  if (message.includes("Venue options are ready")) {
    return "Here are the available venues. Pick one below and I'll invite the players.";
  }
  if (message.includes("Organiser chose venue")) {
    const venue = (event.details && event.details.venue) || "the venue";
    return `Great — I'll book ${venue} and invite the players now.`;
  }
  if (message.includes("Inviting players") || message.includes("Waiting for player replies")) {
    return "I've messaged the players to see who's available.";
  }
  if (message.includes("recovery is required")) {
    return "We're a little short on players, so I've invited some reserves too.";
  }
  if (message.includes("players confirmed. Playing") || message.includes("players confirmed. Recommended format")) {
    const match = message.match(/(\d+) players confirmed\. (?:Playing|Recommended format:?)\s*(\w+)/i);
    return match ? `${match[1]} players are in — we'll play ${match[2]}.` : message;
  }
  if (message.includes("bringing a guest")) {
    return "One player is bringing a guest — I'm getting their skill rating first.";
  }
  if (message.includes("Sent booking confirmation")) {
    return "Confirmations sent — the venue is booked and every player has the final details.";
  }
  if (event.agent === "System" && message.includes("failed")) {
    return "Something went wrong while organising — check the Monitoring logs.";
  }
  return null;
}

function renderChat(session) {
  if (activeThreadId !== "footy") {
    return;
  }
  const goalText = session.goal.split("\nClarifications:")[0];
  const clarifications = session.goal.split("\nClarifications:")[1];

  const bubbles = [chatBubble("user", "You", goalText)];
  if (clarifications) {
    bubbles.push(chatBubble("user", "You", clarifications.trim()));
  }

  (session.activityLog || []).forEach((event) => {
    if (event.agent === "You") {
      bubbles.push(chatBubble("user", "You", event.message));
      return;
    }
    if (event.agent === "Player Reply") {
      bubbles.push(playerReplyBubble(event));
      return;
    }
    const friendly = friendlyMilestone(event);
    if (friendly) {
      bubbles.push(chatBubble("agent", "FootyAgent", friendly));
    }
  });

  const statusMessage = getChatStatusMessage(session);
  if (statusMessage) {
    bubbles.push(chatBubble("agent", "FootyAgent", statusMessage));
  }

  chatThread.innerHTML = bubbles.join("");
  if (session.status === "NEEDS_INFO") {
    chatActions.innerHTML = renderClarificationForm(session.clarificationQuestions || []);
  } else if (session.status === "NEEDS_VENUE_CHOICE") {
    chatActions.innerHTML = renderVenueChoice(session);
  } else {
    chatActions.innerHTML = "";
  }
  chatThread.scrollTop = chatThread.scrollHeight;
}

function renderVenueChoice(session) {
  const venues = session.venueCandidates || [];
  const options = venues
    .map((venue) => {
      const recommended = venue.recommended
        ? `<span class="venue-recommended">Recommended · closest to players</span>`
        : "";
      const reason = venue.recommended && venue.recommendationReason ? `<small>${escapeHtml(venue.recommendationReason)}</small>` : "";
      return `
        <button class="venue-option ${venue.recommended ? "is-recommended" : ""}" data-choose-venue="${escapeHtml(venue.id)}" type="button">
          <span class="venue-option-head">
            <strong>${escapeHtml(venue.name)}</strong>
            ${recommended}
          </span>
          <small>${escapeHtml(venue.location)} · EUR ${escapeHtml(String(venue.pricePerPlayer))}/player · ${escapeHtml((venue.availableSlots?.[0]?.start) || "")}</small>
          ${reason}
        </button>
      `;
    })
    .join("");
  return `
    <div class="venue-choice chat-answer-form">
      <h3>Choose a venue</h3>
      <p>Pick where to play — I'll then invite the players.</p>
      <div class="venue-options">${options}</div>
    </div>
  `;
}

async function handleVenueChoiceClick(event) {
  const button = event.target.closest("[data-choose-venue]");
  if (!button || !currentMatchId) {
    return;
  }
  chatActions.querySelectorAll("[data-choose-venue]").forEach((option) => {
    option.disabled = true;
  });
  button.classList.add("is-choosing");
  try {
    const response = await fetch(`/api/matches/${currentMatchId}/choose-venue`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: button.dataset.chooseVenue }),
    });
    const session = await response.json();
    currentSession = session;
    renderSession(session);
    if (isWaitingForHuman(session.status)) {
      setLoading(false);
      return;
    }
    pollTimer = setInterval(fetchCurrentMatch, 750);
  } catch (error) {
    showUiError(error.message);
  }
}

function chatBubble(role, author, text) {
  const cls = role === "user" ? "user-message" : role === "external" ? "external-message" : "agent-message";
  const initials =
    String(author)
      .trim()
      .split(/\s+/)
      .map((word) => word[0] || "")
      .join("")
      .slice(0, 2)
      .toUpperCase() || "•";
  return `
    <div class="chat-message ${cls}">
      <div class="chat-avatar">${escapeHtml(initials)}</div>
      <div class="chat-bubble">
        <strong>${escapeHtml(author)}</strong>
        <p>${escapeHtml(text)}</p>
      </div>
    </div>
  `;
}

function renderThreadList() {
  const groups = [
    { kind: "main", label: "Organiser" },
    { kind: "player", label: "Players" },
    { kind: "venue", label: "Venues" },
  ];

  threadList.innerHTML = groups
    .map((group) => ({ ...group, items: threads.filter((thread) => thread.kind === group.kind) }))
    .filter((group) => group.items.length)
    .map(renderThreadGroup)
    .join("");
}

function renderThreadGroup(group) {
  // Bulk-reply is only offered for venues; players are answered individually.
  const bulk = group.kind === "venue" ? renderBulkButton("venue") : "";
  const reminder = group.kind === "player" ? renderReminderButton() : "";
  const items = group.items.map(renderThreadItem).join("");
  return `
    <section class="thread-group">
      <header class="thread-group-header">
        <span>${escapeHtml(group.label)}</span>
        <span class="thread-group-actions">${reminder}${bulk}</span>
      </header>
      <div class="thread-group-items">${items}</div>
    </section>
  `;
}

function renderThreadItem(thread) {
  const activeClass = thread.id === activeThreadId ? "active" : "";
  const kindLabel = thread.kind === "main" ? "Main" : thread.kind === "venue" ? "Venue" : "Player";
  const answer = thread.kind === "player" ? answerStatusFor(thread.entityId) : "";
  const badge = answer
    ? `<em class="answer-badge answer-${answer.toLowerCase()}">${escapeHtml(answer)}</em>`
    : `<em>${kindLabel}</em>`;
  const lastReply = getLastUserReply(thread);
  const unread = getUnreadCount(thread);
  const preview = lastReply
    ? `<small class="thread-reply" title="${escapeHtml(lastReply)}">↩ ${escapeHtml(truncate(lastReply, 46))}</small>`
    : `<small>${escapeHtml(thread.subtitle)}</small>`;
  return `
    <button class="thread-item ${activeClass}" data-thread-id="${escapeHtml(thread.id)}" type="button">
      <span>
        <strong>${escapeHtml(thread.name)}</strong>
        ${preview}
      </span>
      ${unread ? `<b class="unread-count">${unread}</b>` : ""}
      ${badge}
    </button>
  `;
}

function answerStatusFor(entityId) {
  if (!currentSession || !entityId) {
    return "";
  }
  const confirmed = (currentSession.confirmedPlayers || []).find((p) => p.id === entityId && !p.isGuest);
  if (confirmed) {
    const status = (confirmed.response && confirmed.response.status) || "YES";
    return status === "CONDITIONAL_YES" ? "YES" : status;
  }
  if ((currentSession.maybePlayers || []).some((p) => p.id === entityId)) {
    return "MAYBE";
  }
  const declined = (currentSession.declinedPlayers || []).find((p) => p.id === entityId);
  if (declined) {
    return declined.injuryFlag ? "INJURED" : "NO";
  }
  return "";
}

function getUnreadCount(thread) {
  if (thread.kind === "main") {
    return Math.max(0, mainVisibleCount(currentSession) - readActivityCount);
  }
  return Math.max(0, incomingMessageCount(thread) - (readCounts[thread.id] || 0));
}

// Only messages FootyAgent/venues/players send count as unread — not the organiser's own replies.
function incomingMessageCount(thread) {
  return thread.messages.filter((message) => message.from !== "you").length;
}

// Count only the bubbles the organiser actually sees in the main thread
// (friendly milestones + forwarded player replies), not every backend event.
function mainVisibleCount(session) {
  if (!session || !session.activityLog) {
    return 0;
  }
  return session.activityLog.reduce((count, event) => {
    if (event.agent === "Player Reply" || friendlyMilestone(event) !== null) {
      return count + 1;
    }
    return count;
  }, 0);
}

function getLastUserReply(thread) {
  for (let i = thread.messages.length - 1; i >= 0; i -= 1) {
    if (thread.messages[i].from === "you") {
      return thread.messages[i].text;
    }
  }
  return "";
}

function truncate(text, max) {
  const clean = String(text).replace(/\s+/g, " ").trim();
  return clean.length > max ? `${clean.slice(0, max - 1)}…` : clean;
}

function renderBulkButton(kind) {
  const count = pendingUnansweredCount(kind);
  const label = kind === "venue" ? "Reply all venues" : "Reply all players";
  return `
    <button class="bulk-reply" data-bulk-kind="${escapeHtml(kind)}" type="button" ${count ? "" : "disabled"}>
      ${escapeHtml(label)}${count ? ` (${count})` : ""}
    </button>
  `;
}

function renderReminderButton() {
  const count = pendingUnansweredCount("player");
  return `
    <span id="reminderCountdown" class="reminder-countdown">${escapeHtml(reminderCountdownText())}</span>
    <button class="bulk-reply reminder-reply" data-remind-players type="button" ${count ? "" : "disabled"}>
      Check reminders
    </button>
  `;
}

function reminderCountdownText() {
  if (!currentSession || currentSession.status !== "NEEDS_PLAYER_REPLIES") {
    return "";
  }
  if (pendingUnansweredCount("player") === 0 || !currentSession.nextReminderAt) {
    return "";
  }
  const remaining = Math.max(0, Math.ceil((Date.parse(currentSession.nextReminderAt) - Date.now()) / 1000));
  return remaining > 0 ? `⏱ next reminder in ${formatCountdown(remaining)}` : "⏱ sending reminders…";
}

function formatCountdown(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

let reminderTickCount = 0;

function reminderTick() {
  const element = document.querySelector("#reminderCountdown");
  if (element) {
    element.textContent = reminderCountdownText();
  }
  if (!currentMatchId || !currentSession || currentSession.status !== "NEEDS_PLAYER_REPLIES") {
    return;
  }
  // Polling pauses while we wait for replies, so refresh the session as the timer elapses
  // (to pick up sent reminders + the next fire time) and periodically otherwise.
  reminderTickCount += 1;
  const nextAt = currentSession.nextReminderAt ? Date.parse(currentSession.nextReminderAt) : null;
  const dueSoon = nextAt !== null && nextAt - Date.now() <= 1000;
  if (dueSoon || reminderTickCount % 5 === 0) {
    fetchCurrentMatch();
  }
}

setInterval(reminderTick, 1000);

function pendingUnansweredCount(kind) {
  if (!currentSession) {
    return 0;
  }
  const pending = kind === "venue" ? currentSession.pendingVenueRequests || [] : currentSession.pendingPlayerRequests || [];
  const replies = kind === "venue" ? currentSession.venueReplies || {} : currentSession.playerReplies || {};
  return pending.filter((entity) => !replies[entity.id]).length;
}

function renderActiveThread() {
  const thread = getActiveThread();
  threadTitle.textContent = thread.name;
  threadSubtitle.textContent = thread.subtitle;
  const showComposer = thread.kind === "main" && (!currentSession || isTerminal(currentSession.status));
  goalComposer.hidden = !showComposer;

  if (thread.kind === "main") {
    if (currentSession) {
      renderChat(currentSession);
    } else {
      chatThread.innerHTML = renderMessages(thread.messages);
      chatActions.innerHTML = "";
    }
    return;
  }

  chatThread.innerHTML = renderMessages(thread.messages);
  chatActions.innerHTML = renderMockReplyComposer(thread);
  chatThread.scrollTop = chatThread.scrollHeight;
}

function renderMessages(messages) {
  return messages
    .map((message) => {
      const role = message.from === "you" ? "user" : message.from === "external" ? "external" : "agent";
      return chatBubble(role, message.author, message.text);
    })
    .join("");
}

function renderMockReplyComposer(thread) {
  const draft = threadDrafts[thread.id] || "";
  return `
    <form class="mock-reply-form" data-thread-id="${escapeHtml(thread.id)}">
      <label class="clarification-field">
        <span>Answer as ${escapeHtml(thread.name)}</span>
        <small>This is a demo reply. It stays in this thread so you can role-play players and venues.</small>
        <textarea name="replyText" rows="3" placeholder="Type a reply...">${escapeHtml(draft)}</textarea>
      </label>
      <div class="quick-replies">
        ${(thread.quickReplies || []).map((reply) => `<button type="button" data-reply="${escapeHtml(reply)}">${escapeHtml(reply)}</button>`).join("")}
      </div>
      <button class="secondary-button" type="submit">Send as ${escapeHtml(thread.name)}</button>
    </form>
  `;
}

function getActiveThread() {
  return threads.find((thread) => thread.id === activeThreadId) || threads[0];
}

function switchThread(event) {
  const button = event.target.closest("[data-thread-id]");
  if (!button) {
    return;
  }
  captureVisibleDraft();
  activeThreadId = button.dataset.threadId;
  openThreadDialog();
  renderThreadList();
  renderActiveThread();
}

function openThreadDialog() {
  isThreadDialogOpen = true;
  threadDialog.hidden = false;
  markActiveThreadRead();
}

function closeThreadDialog() {
  captureVisibleDraft();
  isThreadDialogOpen = false;
  threadDialog.hidden = true;
  renderThreadList();
}

function markActiveThreadRead() {
  const thread = getActiveThread();
  if (thread.kind === "main") {
    readActivityCount = mainVisibleCount(currentSession);
  } else {
    readCounts[thread.id] = incomingMessageCount(thread);
  }
}

function handleThreadDialogClick(event) {
  if (event.target.closest("[data-close-thread]")) {
    closeThreadDialog();
  }
}

function handleThreadDialogKeydown(event) {
  if (event.key === "Escape" && isThreadDialogOpen) {
    closeThreadDialog();
  }
}

function switchMonitorWindow(event) {
  const selected = event.currentTarget.dataset.monitorTab;
  monitorTabs.forEach((tab) => tab.classList.toggle("active", tab.dataset.monitorTab === selected));
  monitorWindows.forEach((windowEl) => windowEl.classList.toggle("active", windowEl.id === `${selected}Monitor`));
}

function useQuickReply(event) {
  const button = event.target.closest("[data-reply]");
  if (!button) {
    return;
  }
  const form = button.closest(".mock-reply-form");
  const textarea = form?.querySelector("textarea[name='replyText']");
  if (textarea) {
    textarea.value = button.dataset.reply;
    threadDrafts[form.dataset.threadId] = textarea.value;
    textarea.focus();
  }
}

function getChatStatusMessage(session) {
  if (session.status === "NEEDS_INFO") {
    return "";
  }
  if (session.status === "NEEDS_PLAYER_REPLIES") {
    return "Reply in the player chats on the left so I know who's in.";
  }
  if (session.status === "NEEDS_VENUE_REPLIES") {
    return "Reply in the venue chats on the left with their slots.";
  }
  if (session.status === "NEEDS_VENUE_CHOICE") {
    return "";
  }
  if (session.status === "NEEDS_VENUE") {
    return "No venue fit the time and budget. Try a higher budget or an earlier time.";
  }
  if (session.status === "ERROR") {
    return "Something went wrong while organising — check the Monitoring logs.";
  }
  if (session.status === "CONFIRMED") {
    const venue = (session.selectedVenue && session.selectedVenue.name) || "the venue";
    return `All set! Match confirmed at ${venue} — ${session.selectedFormat}, ${session.preferredDate} after ${session.preferredTimeAfter}. Balanced teams are in the app.`;
  }
  return "";
}

async function submitClarifications(event) {
  if (!event.target.matches("#clarificationForm")) {
    return;
  }
  event.preventDefault();
  if (!currentMatchId) {
    return;
  }

  const formData = new FormData(event.target);
  const answers = Object.fromEntries(formData.entries());
  setLoading(true);

  try {
    const response = await fetch(`/api/matches/${currentMatchId}/clarify`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers }),
    });
    const session = await response.json();
    currentSession = session;
    renderSession(session);
    if (isWaitingForHuman(session.status)) {
      setLoading(false);
      return;
    }
    pollTimer = setInterval(fetchCurrentMatch, 750);
  } catch (error) {
    showUiError(error.message);
  }
}

async function submitMockThreadReply(event) {
  if (!event.target.matches(".mock-reply-form")) {
    return;
  }
  event.preventDefault();

  const thread = threads.find((item) => item.id === event.target.dataset.threadId);
  const input = event.target.querySelector("textarea[name='replyText']");
  const replyText = input?.value.trim();
  if (!thread || !replyText) {
    return;
  }

  thread.messages.push({
    from: "you",
    author: thread.name,
    text: replyText,
  });
  thread.status = thread.kind === "venue" ? "Venue replied" : "Player replied";
  input.value = "";
  delete threadDrafts[thread.id];
  markActiveThreadRead();
  renderThreadList();
  renderActiveThread();

  if (!currentMatchId || !currentSession || !thread.entityId) {
    return;
  }

  const endpoint = thread.kind === "venue" ? "venue-replies" : "player-replies";
  const isPending =
    thread.kind === "venue"
      ? (currentSession.pendingVenueRequests || []).some((venue) => venue.id === thread.entityId)
      : (currentSession.pendingPlayerRequests || []).some((player) => player.id === thread.entityId);
  if (!isPending) {
    return;
  }

  setLoading(true);
  setReplyButtonLoading(true);
  try {
    const response = await fetch(`/api/matches/${currentMatchId}/${endpoint}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: thread.entityId, reply: replyText }),
    });
    const session = await response.json();
    currentSession = session;
    renderSession(session);
    if (isWaitingForHuman(session.status)) {
      setLoading(false);
      return;
    }
    pollTimer = setInterval(fetchCurrentMatch, 750);
  } catch (error) {
    setReplyButtonLoading(false);
    showUiError(error.message);
  }
}

function setReplyButtonLoading(loading) {
  const button = chatActions.querySelector(".mock-reply-form button[type='submit']");
  if (button) {
    button.classList.toggle("is-loading", loading);
    button.disabled = loading;
  }
}

let bulkReplyInProgress = false;

function handleBulkReplyClick(event) {
  const button = event.target.closest("[data-bulk-kind]");
  if (!button || button.disabled || bulkReplyInProgress) {
    return;
  }
  button.disabled = true;
  button.classList.add("is-loading");
  bulkReplyPending(button.dataset.bulkKind);
}

async function bulkReplyPending(kind) {
  if (!currentMatchId || !currentSession) {
    renderThreadList();
    return;
  }

  const pending = kind === "venue" ? currentSession.pendingVenueRequests || [] : currentSession.pendingPlayerRequests || [];
  const replies = kind === "venue" ? currentSession.venueReplies || {} : currentSession.playerReplies || {};
  const endpoint = kind === "venue" ? "venue-replies" : "player-replies";
  const targets = pending.filter((entity) => !replies[entity.id]);
  if (!targets.length) {
    renderThreadList();
    return;
  }

  bulkReplyInProgress = true;
  setLoading(true);
  let session = currentSession;
  try {
    for (const entity of targets) {
      const thread = threads.find((item) => item.entityId === entity.id && item.kind === kind);
      const reply = defaultBulkReply(thread, kind);
      if (thread) {
        thread.messages.push({ from: "you", author: thread.name, text: reply });
        thread.status = kind === "venue" ? "Venue replied" : "Player replied";
        delete threadDrafts[thread.id];
      }
      const response = await fetch(`/api/matches/${currentMatchId}/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: entity.id, reply }),
      });
      session = await response.json();
    }

    currentSession = session;
    bulkReplyInProgress = false;
    renderSession(session);
    if (isWaitingForHuman(session.status)) {
      setLoading(false);
      return;
    }
    pollTimer = setInterval(fetchCurrentMatch, 750);
  } catch (error) {
    bulkReplyInProgress = false;
    renderThreadList();
    showUiError(error.message);
  }
}

function handleReminderClick(event) {
  const button = event.target.closest("[data-remind-players]");
  if (!button || button.disabled) {
    return;
  }
  invokeReminderAgent();
}

async function invokeReminderAgent() {
  if (!currentMatchId) {
    return;
  }

  setLoading(true);
  try {
    const response = await fetch(`/api/matches/${currentMatchId}/reminders`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    const session = await response.json();
    currentSession = session;
    reminderTickCount = 0;
    renderSession(session);
    setLoading(false);
  } catch (error) {
    showUiError(error.message);
  }
}

function defaultBulkReply(thread, kind) {
  if (thread && thread.quickReplies && thread.quickReplies.length) {
    return thread.quickReplies[0];
  }
  return kind === "venue" ? "Available at 22:00 for EUR 8" : "Yes";
}

function syncThreadsFromSession(session) {
  const venueSuffix = session.selectedVenue ? ` at ${session.selectedVenue.name} (${session.selectedVenue.location})` : "";
  (session.pendingPlayerRequests || []).forEach((player) => {
    const isGuest = Boolean(player.guestQuestion);
    const question = player.question || `Can you play ${session.preferredDate} after ${session.preferredTimeAfter}${venueSuffix}?`;
    const thread = upsertThread({
      id: `player-${player.id}`,
      entityId: player.id,
      name: player.name,
      subtitle: isGuest ? "Guest details" : "Player availability",
      kind: "player",
      status: session.playerReplies?.[player.id] ? "Player replied" : "Awaiting reply",
      quickReplies: player.quickReplies || ["Yes", "Yes, but only after 20:00", "Maybe", "No"],
      messages: [{ from: "agent", author: "FootyAgent", text: question }],
    });
    // Guest follow-up is asked in the host's existing thread, so append it if not shown yet.
    if (isGuest && !thread.messages.some((message) => message.text === question)) {
      thread.messages.push({ from: "agent", author: "FootyAgent", text: question });
    }
    if (session.playerReplies?.[player.id] && !thread.messages.some((message) => message.text === session.playerReplies[player.id])) {
      thread.messages.push({ from: "you", author: thread.name, text: session.playerReplies[player.id] });
    }
  });

  (session.pendingVenueRequests || []).forEach((venue) => {
    const thread = upsertThread({
      id: `venue-${venue.id}`,
      entityId: venue.id,
      name: venue.name,
      subtitle: "Venue inquiry",
      kind: "venue",
      status: session.venueReplies?.[venue.id] ? "Venue replied" : "Awaiting reply",
      quickReplies: ["Available at 22:00 for EUR 8", "No slot after 21:00", "Available at 21:30 for EUR 9"],
      messages: [{ from: "agent", author: "FootyAgent", text: venue.question }],
    });
    if (session.venueReplies?.[venue.id] && !thread.messages.some((message) => message.text === session.venueReplies[venue.id])) {
      thread.messages.push({ from: "you", author: thread.name, text: session.venueReplies[venue.id] });
    }
  });

  (session.reminderMessages || []).forEach((reminder) => {
    const thread = threads.find((item) => item.entityId === reminder.playerId && item.kind === "player");
    if (!thread) {
      return;
    }
    const reminderMarker = `reminder-${reminder.id}`;
    if (thread.messages.some((message) => message.id === reminderMarker)) {
      return;
    }
    thread.messages.push({
      id: reminderMarker,
      from: "agent",
      author: "Reminder Agent",
      text: reminder.message,
    });
  });

  if (session.status === "CONFIRMED") {
    broadcastConfirmationToPlayers(session);
    broadcastConfirmationToVenue(session);
  }
}

function broadcastConfirmationToVenue(session) {
  const venue = session.selectedVenue;
  if (!venue || !venue.id) {
    return;
  }
  const thread = threads.find((item) => item.entityId === venue.id && item.kind === "venue");
  if (!thread || thread.messages.some((item) => item.id === "venue-confirmed-broadcast")) {
    return;
  }
  thread.status = "Booked";
  thread.messages.push({
    id: "venue-confirmed-broadcast",
    from: "agent",
    author: "FootyAgent",
    text: venueConfirmationMessage(session),
  });
}

function venueConfirmationMessage(session) {
  const venue = session.selectedVenue;
  const count = (session.confirmedPlayers || []).length;
  return [
    "Booking confirmed — thank you!",
    `${session.selectedFormat || "Football"} on ${session.preferredDate} after ${session.preferredTimeAfter}.`,
    `${count} players.`,
    venue?.pricePerPlayer ? `EUR ${venue.pricePerPlayer} per player.` : "",
    "Please hold the pitch for us — see you then.",
  ]
    .filter(Boolean)
    .join("\n");
}

function broadcastConfirmationToPlayers(session) {
  const confirmedParticipants = (session.confirmedPlayers || []).filter((player) => player.id && !player.isGuest);
  confirmedParticipants.forEach((player) => {
    const thread = threads.find((item) => item.entityId === player.id && item.kind === "player");
    if (!thread || thread.messages.some((item) => item.id === "match-confirmed-broadcast")) {
      return;
    }
    thread.status = "Confirmed";
    thread.messages.push({
      id: "match-confirmed-broadcast",
      from: "agent",
      author: "FootyAgent",
      text: confirmationMessage(session, player),
    });
  });
}

function confirmationMessage(session, player) {
  const venue = session.selectedVenue;
  const team = playerTeamSummary(session, player);
  return [
    "Confirmed: you are in for the match.",
    `When: ${session.preferredDate} after ${session.preferredTimeAfter}.`,
    `Venue: ${venue?.name || "TBC"}.`,
    `Format: ${session.selectedFormat || "TBC"}.`,
    team ? `Your team: ${team.name}.` : "",
    team ? `Teammates: ${team.players.map((item) => item.name).join(", ")}.` : "",
    venue?.pricePerPlayer ? `Price: EUR ${venue.pricePerPlayer} per player.` : "",
    session.pollUrl ? `Poll: ${session.pollUrl}` : "",
    "Please arrive 10 minutes early so teams can start on time.",
  ]
    .filter(Boolean)
    .join("\n");
}

function playerTeamSummary(session, player) {
  const teams = [
    { name: "Blue Team", players: session.teams?.blueTeam || [] },
    { name: "Red Team", players: session.teams?.redTeam || [] },
  ];
  return teams.find((team) => team.players.some((item) => sameParticipant(item, player))) || null;
}

function sameParticipant(left, right) {
  if (left.id && right.id) {
    return left.id === right.id;
  }
  return left.name === right.name;
}

function upsertThread(nextThread) {
  const existing = threads.find((thread) => thread.entityId === nextThread.entityId && thread.kind === nextThread.kind);
  if (existing) {
    existing.status = nextThread.status;
    existing.quickReplies = nextThread.quickReplies;
    if (existing.messages.length <= 1) {
      existing.messages = nextThread.messages;
    }
    return existing;
  }
  threads.push(nextThread);
  return nextThread;
}

function isWaitingForHuman(status) {
  return ["NEEDS_INFO", "NEEDS_PLAYER_REPLIES", "NEEDS_VENUE_REPLIES", "NEEDS_VENUE_CHOICE"].includes(status);
}

function isTerminal(status) {
  return ["CONFIRMED", "ERROR", "NEEDS_VENUE"].includes(status);
}

function renderClarificationForm(questions) {
  if (!questions.length) {
    return `<div class="empty-result">Checking missing information...</div>`;
  }

  return `
    <form id="clarificationForm" class="clarification-form chat-answer-form">
      ${questions.map(renderClarificationQuestion).join("")}
      <label class="clarification-field">
        <span>Or reply in your own words</span>
        <small>Type a natural answer and FootyAgent will read it — e.g. "next Saturday, 8pm, 6v6, €8".</small>
        <textarea name="freeText" rows="2" placeholder="Type your answer…"></textarea>
      </label>
      <button class="secondary-button" type="submit">Send answer</button>
    </form>
  `;
}

function renderClarificationQuestion(question) {
  const id = escapeHtml(question.id);
  const label = escapeHtml(question.label);
  const help = escapeHtml(question.question);
  const placeholder = escapeHtml(question.placeholder || "");
  const suffix = question.suffix ? `<span>${escapeHtml(question.suffix)}</span>` : "";

  if (question.type === "select") {
    return `
      <label class="clarification-field">
        <span>${label}</span>
        <small>${help}</small>
        <select name="${id}">
          ${(question.options || []).map((option) => `<option value="${escapeHtml(option)}">${escapeHtml(option)}</option>`).join("")}
        </select>
      </label>
    `;
  }

  return `
    <label class="clarification-field">
      <span>${label}</span>
      <small>${help}</small>
      <div class="clarification-input-row">
        <input name="${id}" type="${question.type === "number" ? "number" : "text"}" placeholder="${placeholder}" />
        ${suffix}
      </div>
    </label>
  `;
}

function renderTeam(color, name, players, average) {
  return `
    <section class="team ${color}">
      <h3>${escapeHtml(name)} - avg ${average}</h3>
      <ul>
        ${players.map((player) => `<li>${escapeHtml(player.name)} - ${escapeHtml(player.skillLevel)} - ${player.rating}</li>`).join("")}
      </ul>
    </section>
  `;
}

function renderLogs(events) {
  if (!events.length) {
    liveLogs.textContent = "No agent logs yet.";
    return;
  }

  liveLogs.innerHTML = events
    .map((event) => {
      const payload = Object.keys(event.details || {}).length ? ` ${escapeHtml(JSON.stringify(event.details))}` : "";
      return `<div><strong>#${event.id} [${escapeHtml(event.agent)}]</strong> ${escapeHtml(event.message)}${payload}</div>`;
    })
    .join("");
  liveLogs.scrollTop = liveLogs.scrollHeight;
}

function renderRunStatus(status) {
  const label = statusLabel(status);
  runStatus.textContent = label;
  runStatus.className = `run-status ${status.toLowerCase()}`;
  monitoringStatus.textContent = label;
  monitoringStatus.className = `run-status ${status.toLowerCase()}`;
}

const STATUS_LABELS = {
  IDLE: "Idle",
  NEW: "Planning",
  PLANNING: "Planning",
  NEEDS_INFO: "Needs a few details",
  NEEDS_VENUE_CHOICE: "Choose a venue",
  RUNNING: "Working…",
  NEEDS_PLAYER_REPLIES: "Waiting for players",
  NEEDS_VENUE_REPLIES: "Waiting for venues",
  NEEDS_VENUE: "No venue found",
  CONFIRMED: "Match confirmed",
  ERROR: "Something went wrong",
};

function statusLabel(status) {
  const key = String(status || "").toUpperCase();
  if (STATUS_LABELS[key]) {
    return STATUS_LABELS[key];
  }
  return key
    .toLowerCase()
    .replace(/_/g, " ")
    .replace(/^./, (character) => character.toUpperCase());
}

function renderEventDetails(details = {}) {
  if (!Object.keys(details).length) {
    return "";
  }
  if (Array.isArray(details.plan)) {
    return `<span>${details.plan.map((step, index) => `${index + 1}. ${escapeHtml(step)}`).join("<br>")}</span>`;
  }
  if (Array.isArray(details.players)) {
    return `<span>Players: ${details.players.map((item) => escapeHtml(entityLabel(item))).join(", ")}</span>`;
  }
  if (Array.isArray(details.venues)) {
    return `<span>Venues: ${details.venues.map((item) => escapeHtml(entityLabel(item))).join(", ")}</span>`;
  }
  if (details.reason) {
    return `<span>Reason: ${escapeHtml(details.reason)}</span>`;
  }
  if (Array.isArray(details.checks)) {
    return `<span>${details.checks.map(escapeHtml).join("<br>")}</span>`;
  }
  if (details.message) {
    return `<span>${escapeHtml(details.message)}</span>`;
  }
  if (details.pollUrl) {
    return `<span>Poll URL: ${escapeHtml(details.pollUrl)}</span>`;
  }
  return `<span>${escapeHtml(JSON.stringify(details))}</span>`;
}

function entityLabel(item) {
  if (item && typeof item === "object") {
    return item.name || item.id || "";
  }
  return String(item);
}

function resetRunView() {
  currentMatchId = null;
  currentSession = null;
  activeThreadId = "footy";
  // Drop the demo placeholder threads so a new match's real player/venue threads
  // (and their first questions) show up as fresh, unread notifications.
  threads.splice(1);
  Object.keys(readCounts).forEach((key) => {
    if (key !== "footy") {
      delete readCounts[key];
    }
  });
  readActivityCount = 0;
  renderThreadList();
  timeline.classList.remove("empty-state");
  timeline.innerHTML = `<li class="latest-event"><strong>[UI] Goal submitted.</strong><span>Waiting for Orchestrator to create the plan...</span></li>`;
  liveLogs.innerHTML = `<div><strong>[UI]</strong> Starting live agent workflow.</div>`;
  if (bedrockLog) {
    bedrockLog.textContent = "Waiting for the first Bedrock call...";
  }
  finalResult.innerHTML = `<div class="empty-result">Agents are working. Final result appears when the match is confirmed.</div>`;
  chatThread.innerHTML =
    chatBubble("user", "You", goalInput.value) +
    chatBubble("agent", "FootyAgent", "Reading your goal and checking whether I need anything else.");
  chatActions.innerHTML = "";
  threadTitle.textContent = "FootyAgent";
  threadSubtitle.textContent = "Main organizer thread";
  goalComposer.hidden = false;
  runStatus.textContent = "Starting";
  runStatus.className = "run-status running";
  monitoringStatus.textContent = "Starting";
  monitoringStatus.className = "run-status running";
}

function showUiError(message) {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
  timeline.innerHTML = `<li><strong>[UI]</strong><span>${escapeHtml(message)}</span></li>`;
  liveLogs.innerHTML += `<div><strong>[UI]</strong> ${escapeHtml(message)}</div>`;
  runStatus.textContent = "Error";
  runStatus.className = "run-status error";
  setLoading(false);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
