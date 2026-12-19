"use strict";
const { spawn } = require("node:child_process");
const assert = require("node:assert/strict");

(async () => {
  const port = 34000 + Math.floor(Math.random() * 1000);
  const child = spawn(process.execPath, ["server.js"], { cwd:__dirname, env:{...process.env, PORT:String(port)}, stdio:"ignore" });
  const base = `http://127.0.0.1:${port}`;
  try {
    let ready = false;
    for (let i=0;i<40;i++) {
      try { const r=await fetch(base+"/health"); if(r.ok){ready=true;break;} } catch {}
      await new Promise(resolve=>setTimeout(resolve,150));
    }
    assert.equal(ready,true,"server should become healthy");
    for (const route of ["/","/guide","/terms","/privacy","/legal/terms-of-service","/legal/privacy-policy","/contact"]) {
      const response=await fetch(base+route);
      assert.equal(response.status,200,`${route} should be served`);
      assert.match(response.headers.get("content-type")||"",/text\/html/);
      const body=await response.text();
      assert.ok(body.length>500,`${route} should contain page content`);
      if (route.includes("terms")) assert.match(body,/Terms of Service/);
      if (route.includes("privacy")) assert.match(body,/Privacy Policy/);
    }
    const me=await fetch(base+"/api/me");
    assert.equal(me.status,200);
    assert.deepEqual(await me.json(),{authenticated:false,user:null,linkedRoleReady:false,roleConnectionError:null});
    const oauth=await fetch(base+"/auth/discord",{redirect:"manual"});
    assert.equal(oauth.status,503,"OAuth must fail clearly when required credentials are absent");
    const missing=await fetch(base+"/not-a-page");
    assert.equal(missing.status,404);
    console.log("ASTRIX website smoke tests passed");
  } finally {
    child.kill("SIGTERM");
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
