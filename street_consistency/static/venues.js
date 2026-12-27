const main = document.querySelector(".lookup");
const form = document.getElementById("search");
const message = document.getElementById("announcement");
const phone = matchMedia("(max-width: 730px)");
let selected = "";
let limit = 40;
let lastY = 0;
let pending;

async function update(action = "search") {
  cancelCheck();
  pending?.abort();
  const controller = new AbortController();
  pending = controller;
  const params = new URLSearchParams(new FormData(form));
  params.set("selected", selected);
  params.set("limit", limit);
  main.setAttribute("aria-busy", "true");
  try {
    const response = await fetch("/lookup?" + params, {signal: controller.signal});
    if (!response.ok) throw new Error();
    const template = document.createElement("template");
    template.innerHTML = await response.text();
    if (controller.signal.aborted) return;
    if (template.content.querySelector(".problem")) {
      main.replaceChildren(template.content);
      return;
    }
    const previous = document.querySelector(".options");
    const scroll = action === "search" ? 0 : previous?.scrollTop || 0;
    const oldCount = document.querySelectorAll(".option").length;
    const counts = JSON.parse(template.content.getElementById("results").dataset.counts);
    for (const option of form.elements.status.options) {
      option.textContent = option.dataset.label + " (" + (counts[option.value] || 0) + ")";
    }
    for (const id of ["results", "detail"]) {
      document.getElementById(id).replaceWith(template.content.getElementById(id));
    }
    document.querySelector(".options").scrollTop = scroll;
    const current = document.querySelector(".option[aria-current=true]");
    selected = current?.value || "";
    const count = document.querySelector(".result-count").textContent;
    message.textContent = current
      ? [count, document.querySelector("#detail h2").textContent, form.elements.method.value,
         document.querySelector("#detail .identity .badge").textContent.trim()].join(". ")
      : "No results";
    if (action === "more") document.querySelectorAll(".option")[oldCount]?.focus();
    const single = document.getElementById("results").dataset.total === "1";
    const confirmed = (action === "open" && params.get("selected") === selected) || (action === "submit" && single);
    if (action === "submit" && current && !single) {
      const hint = document.createElement("small");
      hint.textContent = "Choose a venue below. No external checks started.";
      document.querySelector(".result-count").append(hint);
      message.textContent = count + ". " + hint.textContent;
      hint.scrollIntoView({block: "nearest"});
    }
    if (current) prepareEvidence(confirmed);
    if (current && confirmed) {
      if (phone.matches) {
        lastY = scrollY;
        main.classList.add("show");
        scrollTo(0, 0);
        document.getElementById("detail").focus({preventScroll: true});
      } else document.getElementById("detail").focus();
    }
  } catch (error) {
    if (controller.signal.aborted) return;
    document.getElementById("results").innerHTML =
      '<div class="message" role="alert">Lookup unavailable. Check the local server.<button id="retry">Try again</button></div>';
    document.getElementById("detail").replaceChildren();
  } finally {
    if (!controller.signal.aborted) main.removeAttribute("aria-busy");
  }
}

function back() {
  cancelCheck();
  main.classList.remove("show");
  scrollTo(0, lastY);
  document.querySelector(".option[aria-current=true]")?.focus({preventScroll: true});
}

form.oninput = () => {
  limit = 40;
  update();
};
form.onsubmit = event => {
  event.preventDefault();
  update("submit");
};
main.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.matches(".option")) {
    selected = button.value;
    update("open");
  } else if (button.id === "back") {
    back();
  } else if (button.id === "more") {
    limit += 40;
    update("more");
  } else if (button.id === "reset" || button.id === "retry") {
    if (button.id === "reset") form.reset();
    selected = "";
    form.querySelector("input").focus();
    form.oninput();
  }
});
document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  if (main.classList.contains("show")) back();
  else if (event.target.closest("#detail")) document.querySelector(".option[aria-current=true]")?.focus();
});
phone.addEventListener("change", () => main.classList.remove("show"));
const offline = document.getElementById("offline");
offline.checked = sessionStorage.getItem("offline") === "yes";
let sequence = 0;
let reading;
let mapping;
function cancelCheck() {
  sequence++;
  reading?.abort();
  mapping?.abort();
}
offline.onchange = () => {
  sessionStorage.setItem("offline", offline.checked ? "yes" : "no");
  cancelCheck();
  const report = document.getElementById("report");
  const map = document.getElementById("map-report");
  if (map) map.textContent = offline.checked ? "Offline · Map check skipped." : "Select the venue again to check.";
  if (report) delete report.dataset.status;
  if (report) report.textContent = offline.checked ? "Offline · Website check skipped." : "Select the venue again to check.";
};

function post(path, body, signal) {
  return fetch(path, {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify(body), signal});
}

function prepareEvidence(confirmed) {
  const detail = document.getElementById("detail");
  const selection = {venue: selected, checksum: detail.dataset.checksum};
  detail.querySelector(".metadata").append(document.getElementById("website").content.cloneNode(true));
  const report = detail.querySelector("#report");
  const manual = detail.querySelector(".manual");
  if (manual) {
    manual.hidden = !confirmed;
    if (confirmed) setupReview(detail, selection);
    const editor = manual.querySelector("form");
    editor.onsubmit = async event => {
      event.preventDefault();
      const feedback = editor.querySelector("[role=status]");
      editor.querySelector("button").disabled = true;
      try {
        const response = await post("/admin/observations", {...selection, ...Object.fromEntries(new FormData(editor))});
        if (!response.ok) throw Error();
        feedback.textContent = response.status === 200
          ? "Already saved. No duplicate was added."
          : "Saved locally. The graph is unchanged.";
        if (response.status === 201) detail.dispatchEvent(new Event("evidencechanged"));
      } catch {
        feedback.textContent = "Not saved. Check your session, date and source URL.";
      } finally {
        editor.querySelector("button").disabled = false;
      }
    };
  }
  function button(label, choice) {
    const control = document.createElement("button");
    control.textContent = label;
    control.onclick = () => read(choice);
    report.append(control);
  }
  async function read(choice) {
    reading?.abort();
    sequence++;
    if (offline.checked) return;
    reading = new AbortController();
    const id = sequence;
    delete report.dataset.status;
    report.textContent = "Checking the listed website…";
    try {
      const response = await post("/check", {...selection, request_id: id, choice}, reading.signal);
      if (!response.ok) throw Error();
      const data = await response.json();
      if (sequence !== id || data.venue !== selected || data.request_id !== id) return;
      const state = detail.querySelector(".pending");
      if (state && (data.status === "conflict" || data.postal_match === "differs")) {
        state.textContent = data.linked_match === "matches"
          ? "⚠ Blocked · Website supports the current link. Investigate a possible postal error."
          : "⚠ Blocked · Resolve conflicting website evidence before proposing a change.";
        detail.querySelector(".target").textContent = "Graph match only";
      }
      report.dataset.status = data.status;
      const headline = document.createElement(data.address ? "strong" : "span");
      headline.textContent = data.address || data.reason;
      report.replaceChildren(headline);
      const note = document.createElement("small");
      note.textContent = [data.address && data.reason, data.method, data.checked].filter(Boolean).join(" · ");
      report.append(note);
      for (const source of [data.source, ...(data.other_sources || [])]) {
        if (!source || data.status === "blocked") continue;
        const link = document.createElement("a");
        link.href = source;
        link.rel = "noopener noreferrer";
        link.target = "_blank";
        link.textContent = source;
        report.append(link);
      }
      for (const url of data.choices || []) button(url, url);
      if (["blocked", "unreachable", "no_address"].includes(data.status)) button("Retry", choice);
    } catch {
      if (sequence !== id) return;
      report.textContent = "Website check unavailable.";
      button("Retry", choice);
    }
  }
  const map = detail.querySelector("#map-report");
  if (map) {
    if (offline.checked) map.textContent = "Offline · Map check skipped.";
    else if (confirmed) checkMap(map, selection);
    else map.textContent = "Select a venue to check OpenStreetMap.";
  }
  if (offline.checked) report.textContent = "Offline · Website check skipped.";
  else if (confirmed) read();
  else report.textContent = "Select a venue to check its listed website.";
}
async function checkMap(map, selection) {
  mapping?.abort();
  const controller = new AbortController();
  mapping = controller;
  map.textContent = "Checking OpenStreetMap…";
  function retry() {
    const button = document.createElement("button");
    button.textContent = "Retry map check";
    button.onclick = () => checkMap(map, selection);
    map.append(button);
  }
  try {
    const response = await post("/osm/check", selection, controller.signal);
    if (!response.ok) throw Error();
    const data = await response.json();
    if (controller.signal.aborted || data.venue !== selected) return;
    const headline = document.createElement(data.address ? "strong" : "span");
    headline.textContent = data.address || data.reason;
    map.replaceChildren(headline);
    const note = document.createElement("small");
    note.textContent = [data.address && data.reason, data.checked && "Overpass",
      data.checked, data.cached && "Cached"].filter(Boolean).join(" · ");
    map.append(note);
    if (data.source) {
      const link = document.createElement("a");
      link.href = data.source;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "View " + data.ref + " ↗";
      map.append(link);
    }
    if (["busy", "unavailable"].includes(data.status)) retry();
  } catch {
    if (controller.signal.aborted) return;
    map.textContent = "Map check unavailable.";
    retry();
  }
}
update();
