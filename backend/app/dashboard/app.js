"use strict";

const KEY_STORAGE = "scamstop_reviewer_key";
const state = { key: sessionStorage.getItem(KEY_STORAGE) || "", totp: "" };
const $ = (id) => document.getElementById(id);

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs || {})) {
    if (name === "class") node.className = value;
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  for (const child of children) {
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function setStatus(message, kind) {
  const line = $("status-line");
  line.textContent = message;
  line.className = kind ? `status ${kind}` : "status";
}

async function api(path, options = {}) {
  const headers = { "X-Reviewer-Key": state.key, ...(options.headers || {}) };
  if (state.totp) headers["X-Reviewer-TOTP"] = state.totp;
  if (options.body) headers["Content-Type"] = "application/json";
  const response = await fetch(`/api/v1${path}`, { ...options, headers });
  if (!response.ok) {
    let code = `http_${response.status}`;
    try {
      const body = await response.json();
      if (body && body.error && body.error.code) code = body.error.code;
    } catch { /* non-JSON error body */ }
    throw new Error(code);
  }
  return response.json();
}

function switchTab(name) {
  const tabs = ["detections", "events", "devices", "integrity"];
  for (const tab of tabs) {
    const selected = tab === name;
    const button = $(`tab-${tab}`);
    button.setAttribute("aria-selected", selected ? "true" : "false");
    button.tabIndex = selected ? 0 : -1;
    $(`panel-${tab}`).hidden = !selected;
  }
}

function card(severity, title, metaLines, actions) {
  const cardNode = el("li", { class: `card sev-${severity}` }, el("h3", {}, title));
  for (const line of metaLines) cardNode.append(el("div", { class: "meta mono" }, line));
  if (actions && actions.length) {
    const row = el("div", { class: "actions" });
    for (const action of actions) row.append(action);
    cardNode.append(row);
  }
  return cardNode;
}

async function loadDetections() {
  const filter = $("status-filter").value;
  const query = filter ? `?status=${encodeURIComponent(filter)}` : "";
  const items = await api(`/security/detections${query}`);
  const list = $("detection-list");
  list.replaceChildren();
  if (!items.length) {
    list.append(el("li", { class: "empty" }, "No detections for this filter."));
    return;
  }
  for (const item of items) {
    const actions = [];
    for (const next of ["acknowledged", "resolved", "false_positive"]) {
      if (item.status === next) continue;
      actions.push(
        el("button", { type: "button", onclick: () => setDetectionStatus(item.id, next) },
          next.replace("_", " "))
      );
    }
    list.append(card(item.severity, item.title, [
      `rule: ${item.rule_id} | status: ${item.status} | seen: ${item.occurrence_count}`,
      `subject: ${item.subject_key}`,
      `last seen: ${item.last_seen_at}`,
    ], actions));
  }
}

async function setDetectionStatus(id, next) {
  try {
    await api(`/security/detections/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status: next }),
    });
    setStatus(`Detection marked ${next.replace("_", " ")}.`, "ok");
    await loadDetections();
  } catch (error) {
    setStatus(`Could not update detection: ${error.message}`, "error");
  }
}

async function loadEvents() {
  const type = $("event-filter").value.trim();
  const query = type ? `?event_type=${encodeURIComponent(type)}` : "";
  const items = await api(`/security/events${query}`);
  const list = $("event-list");
  list.replaceChildren();
  if (!items.length) {
    list.append(el("li", { class: "empty" }, "No security events."));
    return;
  }
  for (const item of items) {
    list.append(card(item.severity, item.event_type, [
      `source: ${item.source} | at: ${item.occurred_at}`,
      `subject: ${item.subject_hash || "n/a"} | device: ${item.device_id || "n/a"}`,
      `payload: ${JSON.stringify(item.payload)}`,
    ]));
  }
}

async function loadDevices() {
  const items = await api("/security/devices");
  const list = $("device-list");
  list.replaceChildren();
  if (!items.length) {
    list.append(el("li", { class: "empty" }, "No registered devices."));
    return;
  }
  for (const item of items) {
    const actions = item.revoked_at ? [] : [
      el("button", { type: "button", onclick: () => revokeDevice(item.device_id) },
        "Revoke sessions"),
    ];
    list.append(card("info", `${item.platform} ${item.device_id}`, [
      `app version: ${item.app_version || "unknown"}`,
      `created: ${item.created_at}`,
      `revoked: ${item.revoked_at || "no"}`,
    ], actions));
  }
}

async function revokeDevice(deviceId) {
  if (!window.confirm(`Revoke all sessions for device ${deviceId}?`)) return;
  const approverKey = (window.prompt("Second reviewer key (four-eyes approval):") || "").trim();
  if (!approverKey) {
    setStatus("Revoke cancelled: second reviewer approval required.", "error");
    return;
  }
  const approverTotp = (window.prompt("Approver TOTP (blank if MFA disabled):") || "").trim();
  const approval = { "X-Approver-Key": approverKey };
  if (approverTotp) approval["X-Approver-TOTP"] = approverTotp;
  try {
    const result = await api(`/security/devices/${deviceId}/revoke`, {
      method: "POST",
      headers: approval,
    });
    setStatus(`Revoked ${result.revoked_sessions} session(s).`, "ok");
    await loadDevices();
  } catch (error) {
    setStatus(`Revoke failed: ${error.message}`, "error");
  }
}

async function loadIntegrity() {
  try {
    const result = await api("/security/integrity");
    $("integrity-output").textContent = JSON.stringify(result, null, 2);
    setStatus(result.ok ? "Integrity checks pass." : "Integrity check failed.", result.ok ? "ok" : "error");
  } catch (error) {
    setStatus(`Integrity check failed: ${error.message}`, "error");
  }
}

async function refreshAll() {
  try {
    await loadDetections();
    setStatus("Unlocked.", "ok");
  } catch (error) {
    setStatus(`Request failed: ${error.message}`, "error");
  }
}

function lock(message) {
  state.key = "";
  state.totp = "";
  sessionStorage.removeItem(KEY_STORAGE);
  $("reviewer-key").value = "";
  $("reviewer-totp").value = "";
  $("main").hidden = true;
  $("lock-button").hidden = true;
  $("detection-list").replaceChildren();
  $("event-list").replaceChildren();
  $("device-list").replaceChildren();
  $("integrity-output").textContent = "Not checked yet.";
  setStatus(message || "Locked.", "");
}

async function unlock(event) {
  if (event) event.preventDefault();
  const key = $("reviewer-key").value.trim();
  if (!key) return;
  state.key = key;
  state.totp = $("reviewer-totp").value.trim();
  try {
    const me = await api("/security/me");
    sessionStorage.setItem(KEY_STORAGE, key);
    $("main").hidden = false;
    $("lock-button").hidden = false;
    await refreshAll();
    setStatus(`Unlocked as ${me.reviewer_id}.`, "ok");
  } catch (error) {
    lock(`Unlock failed: ${error.message}`);
    setStatus(`Unlock failed: ${error.message}`, "error");
  }
}

function bind() {
  $("key-form").addEventListener("submit", unlock);
  $("lock-button").addEventListener("click", () => lock());
  $("status-filter").addEventListener("change", () => loadDetections().catch(showError));
  $("refresh-detections").addEventListener("click", () => loadDetections().catch(showError));
  $("refresh-events").addEventListener("click", () => loadEvents().catch(showError));
  $("event-filter").addEventListener("keydown", (event) => {
    if (event.key === "Enter") loadEvents().catch(showError);
  });
  $("refresh-devices").addEventListener("click", () => loadDevices().catch(showError));
  $("run-integrity").addEventListener("click", loadIntegrity);
  const tabs = ["detections", "events", "devices", "integrity"];
  tabs.forEach((name, index) => {
    const button = $(`tab-${name}`);
    button.addEventListener("click", () => {
      switchTab(name);
      if (name === "detections") loadDetections().catch(showError);
      if (name === "events") loadEvents().catch(showError);
      if (name === "devices") loadDevices().catch(showError);
    });
    button.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
      const step = event.key === "ArrowRight" ? 1 : -1;
      const target = tabs[(index + step + tabs.length) % tabs.length];
      switchTab(target);
      $(`tab-${target}`).focus();
    });
  });
}

function showError(error) {
  setStatus(`Request failed: ${error.message}`, "error");
}

bind();
if (state.key) {
  $("reviewer-key").value = state.key;
  unlock();
}
