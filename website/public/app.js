const loginButton=document.getElementById("login-button"),joinLogin=document.getElementById("join-login"),panel=document.getElementById("account-panel");
document.getElementById("year").textContent=new Date().getFullYear();
document.querySelector(".menu-toggle").addEventListener("click",()=>document.querySelector(".nav nav").classList.toggle("open"));
function login(){window.location.href="/auth/discord"}
loginButton.addEventListener("click",login);joinLogin.addEventListener("click",login);
async function refreshAccount(){try{const r=await fetch("/api/me",{credentials:"same-origin"});const data=await r.json();if(data.authenticated){loginButton.textContent=data.user.global_name||data.user.username;panel.hidden=false;panel.innerHTML=`<strong>Connected to ASTRIX</strong><p>Discord: ${escapeText(data.user.global_name||data.user.username)}</p><p>${data.linkedRoleReady?"Linked Role connection updated.":"Your account is connected. Linked Role metadata may need setup."}</p><button class="button button-small" id="logout">Disconnect</button>`;document.getElementById("logout").addEventListener("click",async()=>{await fetch("/auth/logout",{method:"POST"});location.reload()})}}catch{}}
function escapeText(value){return String(value).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
refreshAccount();
const params=new URLSearchParams(location.search);if(params.has("login")){const status=params.get("login");if(status==="error")alert("Discord sign-in could not be completed. Please try again.");if(status==="cancelled")alert("Discord sign-in was cancelled.");history.replaceState({}, "", "/")}
