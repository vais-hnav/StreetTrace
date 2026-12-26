const main = document.querySelector(".lookup");
const form = document.getElementById("search");
const message = document.getElementById("announcement");
const phone = matchMedia("(max-width: 730px)");
let selected = "";
let limit = 40;
let lastY = 0;
let pending;

async function update(action = "search") {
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
    if (current && (action === "open" || (action === "submit" && single))) {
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
update();
