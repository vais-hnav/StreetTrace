function setupReview(detail, selection) {
  const panel = detail.querySelector(".candidate");
  if (!panel.querySelector(".pending")) return;
  const summary = panel.querySelector(".pending");
  const open = document.createElement("button");
  const content = document.createElement("section");
  const status = document.createElement("p");
  status.setAttribute("role", "status");
  open.textContent = "Review and preview";
  content.className = "review";
  panel.append(open, content, status);

  function close() {
    content.replaceChildren();
    open.hidden = false;
    open.focus();
  }

  detail.addEventListener("evidencechanged", () => {
    if (content.firstElementChild) {
      close();
      status.textContent = "Evidence changed. Reopen the preview before deciding.";
    }
  });

  async function send(path, body) {
    const response = await post(path, {...selection, ...body});
    if (response.status === 403) {
      location.replace("/");
      throw Error("Session ended.");
    }
    if (!response.ok) {
      const error = await response.json();
      throw Error(typeof error.detail === "string" ? error.detail : "Check the reviewer and reason.");
    }
    return response;
  }

  open.onclick = async () => {
    open.disabled = true;
    status.textContent = "Checking the source and proposal…";
    try {
      const response = await send("/admin/preview", {});
      content.innerHTML = await response.text();
      if (!detail.isConnected) return;
      status.textContent = "";
      open.hidden = true;
      const heading = content.querySelector("h3");
      if (heading.dataset.state !== "pending") {
        summary.textContent = heading.textContent;
      }
      heading.focus();
      const cancel = content.querySelector(".cancel");
      cancel.onclick = close;
      content.onkeydown = event => {
        if (event.key === "Escape") {
          event.stopPropagation();
          if (!cancel.disabled) close();
        }
      };
      const editor = content.querySelector("form");
      if (!editor) return;
      const fields = editor.elements;
      const approve = editor.querySelector('[value="approve"]');
      const save = editor.querySelector(".save");
      editor.oninput = () => {
        approve.disabled = !fields.confirmed?.checked;
        if (approve.disabled) approve.checked = false;
        save.disabled = !(fields.action.value && fields.reviewer.value.trim() && fields.reason.value.trim());
      };
      editor.onsubmit = async event => {
        event.preventDefault();
        if (save.disabled) return;
        const body = {...editor.dataset, ...Object.fromEntries(new FormData(editor)),
          confirmed: !!fields.confirmed?.checked};
        editor.inert = true;
        save.disabled = cancel.disabled = true;
        status.textContent = "Saving decision…";
        try {
          await send("/admin/decisions", body);
          close();
          const label = {approve: "Approved", reject: "Rejected", defer: "Deferred"}[body.action];
          status.textContent = label + " · Saved privately. The dataset is unchanged.";
          panel.querySelector(".pending").textContent = label + " · Private decision";
        } catch (error) {
          editor.inert = false;
          cancel.disabled = false;
          editor.oninput();
          status.textContent = "Save unconfirmed. " + error.message + " Reopen the preview to check.";
        }
      };
    } catch (error) {
      status.textContent = error.message + " Try again.";
    } finally {
      open.disabled = false;
    }
  };
}
