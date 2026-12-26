async function showDataset() {
  const container = document.getElementById("dataset");
  if (container.querySelector(".loading")) {
    try {
      const response = await fetch("/dataset");
      if (!response.ok) throw new Error("Dataset request failed");
      // The server renders this fragment with the same autoescaped template as the page.
      container.innerHTML = await response.text();
    } catch {
      container.querySelector(".loading").hidden = true;
      document.getElementById("connection-error").hidden = false;
      return;
    }
  }

  const copy = document.getElementById("copy");
  if (!copy || !navigator.clipboard) return;
  copy.hidden = false;
  const checksum = document.getElementById("checksum");
  const feedback = document.getElementById("feedback");
  let reset;
  copy.addEventListener("click", async () => {
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(checksum.textContent);
      copy.querySelector("span").textContent = "Copied";
      feedback.textContent = "Checksum copied.";
    } catch {
      feedback.classList.remove("sr");
      feedback.textContent = "Select the checksum and copy it manually.";
    }
    reset = setTimeout(() => {
      copy.querySelector("span").textContent = "Copy";
      feedback.textContent = "";
      feedback.classList.add("sr");
    }, 3000);
  });
}

showDataset();

// The overview is replaced asynchronously when the input finishes loading.
document.addEventListener("click", async event => {
  const button = event.target.closest("#export-open, #export-save, #export-cancel");
  if (!button || button.disabled) return;
  const open = document.querySelector("#export-open");
  const area = document.querySelector("#export");
  const status = document.querySelector("#export-status");
  const preview = button === open;
  const confirmed = button.id === "export-save";
  for (const control of [open, ...area.querySelectorAll("button")]) control.disabled = true;
  status.textContent = preview ? "Checking approvals…" : confirmed ? "Creating and verifying the copy…" : "Cancelling…";
  try {
    const response = await fetch(preview ? "/admin/exports/preview" : "/admin/exports", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ticket: button.dataset.ticket, confirmed})
    });
    if (response.status === 403) return location.replace("/");
    if (!response.ok) throw Error((await response.json()).detail);
    status.textContent = "";
    area.innerHTML = await response.text();
    open.hidden = !!area.firstElementChild;
    area.querySelector("h2")?.focus();
  } catch (error) {
    area.replaceChildren();
    open.hidden = false;
    status.textContent = error.message + " Check the export folder before retrying.";
  } finally {
    open.disabled = false;
    if (!open.hidden) open.focus();
  }
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") document.querySelector("#export-cancel")?.click();
});
