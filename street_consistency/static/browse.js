const form = document.querySelector(".criteria");
for (const select of form.querySelectorAll("select")) {
  select.onchange = () => { if (form.checkValidity()) form.requestSubmit(); };
}
const dialog = document.querySelector("dialog");
const contents = document.querySelector("#contents");
let pending;
dialog.onclose = () => pending?.abort();
for (const row of document.querySelectorAll(".record")) {
  row.onclick = async () => {
    document.querySelector(".record[aria-current]")?.removeAttribute("aria-current");
    row.setAttribute("aria-current", "true");
    contents.textContent = "Loading venue…";
    dialog.showModal();
    dialog.scrollTop = 0;
    const params = new URLSearchParams({q: row.value, selected: row.value, method: dialog.dataset.method});
    const controller = new AbortController();
    pending = controller;
    try {
      const response = await fetch("/lookup?" + params, {signal: controller.signal});
      const template = document.createElement("template");
      template.innerHTML = await response.text();
      if (controller.signal.aborted) return;
      const detail = template.content.querySelector("#detail");
      if (!detail || template.content.querySelector(".option[aria-current=true]")?.value !== row.value) throw Error();
      contents.replaceChildren(detail);
    } catch {
      if (!controller.signal.aborted) contents.textContent = "Could not load this venue. Close and try again.";
    }
  };
}
