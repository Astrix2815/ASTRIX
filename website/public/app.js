"use strict";
const loginButton = document.getElementById("login-button");
const joinLogin = document.getElementById("join-login");
const panel = document.getElementById("account-panel");
const notice = document.getElementById("site-notice");
const menuToggle = document.querySelector(".menu-toggle");
const primaryNavigation = document.getElementById("primary-navigation");

document.querySelectorAll(".site-year, #year").forEach(node => {
  node.textContent = String(new Date().getFullYear());
});
function setMenuOpen(open) {
  if (!menuToggle || !primaryNavigation) return;
  primaryNavigation.classList.toggle("open", open);
  menuToggle.setAttribute("aria-expanded", String(open));
  menuToggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
}
if (menuToggle && primaryNavigation) {
  menuToggle.addEventListener("click", () => setMenuOpen(menuToggle.getAttribute("aria-expanded") !== "true"));
  primaryNavigation.querySelectorAll("a").forEach(link => link.addEventListener("click", () => setMenuOpen(false)));
  document.addEventListener("keydown", event => { if (event.key === "Escape") setMenuOpen(false); });
}
function announce(message) {
  if (!notice) return;
  notice.textContent = message;
  notice.hidden = false;
}
function login() { window.location.assign("/auth/discord"); }
[loginButton, joinLogin].filter(Boolean).forEach(button => button.addEventListener("click", login));
function escapeText(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  }[character]));
}
async function refreshAccount() {
  try {
    const response = await fetch("/api/me", { credentials:"same-origin", cache:"no-store" });
    if (!response.ok) throw new Error("Account lookup failed.");
    const data = await response.json();
    if (!data.authenticated || !panel) return;
    const username = data.user.global_name || data.user.username;
    if (loginButton) loginButton.textContent = "Connected: " + username;
    const linkedRoleMessage = data.linkedRoleReady
      ? "Linked Role connection updated."
      : data.roleConnectionError
        ? "Discord is connected, but the Linked Role update failed: " + escapeText(data.roleConnectionError)
        : "Discord is connected. Linked Role status has not been confirmed.";
    panel.hidden = false;
    panel.innerHTML = `<strong>Discord account connected</strong>
      <p>Discord: ${escapeText(username)}</p>
      <p>${linkedRoleMessage}</p>
      <p class="account-help">Signing out here clears this website session. To revoke ASTRIX access completely, review <a href="https://discord.com/users/@me/authorized-apps" target="_blank" rel="noopener noreferrer">Discord Authorized Apps</a>.</p>
      <button class="button button-small" id="logout" type="button">Sign out</button>`;
    const logoutButton = document.getElementById("logout");
    if (logoutButton) logoutButton.addEventListener("click", async () => {
      logoutButton.disabled = true;
      try {
        const result = await fetch("/auth/logout", { method:"POST", credentials:"same-origin" });
        if (!result.ok) throw new Error("Sign out failed.");
        location.reload();
      } catch {
        logoutButton.disabled = false;
        announce("Could not sign out. Please retry.");
      }
    });
  } catch {
    // Account lookup is optional; public pages remain usable when it is unavailable.
  }
}
refreshAccount();
const params = new URLSearchParams(location.search);
if (params.has("login")) {
  const status = params.get("login");
  if (status === "success") announce("Your Discord account is connected to ASTRIX.");
  else if (status === "error") announce("Discord sign-in failed. Check the ASTRIX Website OAuth settings and try again.");
  else if (status === "role-error") announce("Your Discord account connected, but the Linked Role update failed. Review the role connection setup and reconnect.");
  else if (status === "cancelled") announce("Discord sign-in was cancelled.");
  history.replaceState({}, "", location.pathname + location.hash);
}
