// Recheck the session when the browser restores a cached document or another tab signs out.
const adminSeconds = Number(document.body.dataset.sessionSeconds);
const accessChannel = "BroadcastChannel" in window ? new BroadcastChannel("streettrace-mode") : null;

window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.replace("/");
});
if (adminSeconds > 0) {
  window.setTimeout(() => window.location.replace("/"), Math.ceil(adminSeconds * 1000) + 100);
  if (accessChannel) {
    accessChannel.onmessage = () => window.location.replace("/");
  }
}
if (!adminSeconds && location.search === "?signed_out=1") {
  history.replaceState(null, "", "/");
  accessChannel?.postMessage("logout");
}
