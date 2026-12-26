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
