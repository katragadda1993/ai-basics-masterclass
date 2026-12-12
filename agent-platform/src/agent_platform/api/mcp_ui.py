"""Small, dependency-free MCP configuration page.

The page edits declarative server profiles only. It deliberately cannot launch a
server, resolve secrets, connect to a peer, or grant tool permissions.
"""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["mcp-ui"])

@router.get("/mcp", response_class=HTMLResponse, include_in_schema=False)
def mcp_settings() -> str:
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MCP settings · Agent Platform</title>
<style>
body{font:16px system-ui;max-width:920px;margin:36px auto;padding:0 18px;color:#202124}
label{display:block;margin-top:12px}input,select,textarea,button{font:inherit;padding:9px;box-sizing:border-box;width:100%;margin:5px 0}
button{cursor:pointer;background:#202124;color:white;border:0;border-radius:5px}
fieldset{border:1px solid #bbb;border-radius:7px;margin:14px 0;padding:14px}
pre{white-space:pre-wrap;background:#f4f4f4;padding:12px;overflow-wrap:anywhere}
small{color:#555}.entry{border-top:1px solid #ddd;padding:12px 0}
.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:600px){.row{grid-template-columns:1fr}}
</style></head><body>
<h1>MCP server settings</h1>
<p>Manage local configuration profiles. Saving a profile does not start a process,
connect to a remote server, resolve credentials, or grant access to any tool.</p>
<p><a href="/">Back to workspace</a></p>
<div id="status" role="status" aria-live="polite"></div>
<fieldset><legend>Server profile</legend>
<label>Server name <input id="name" maxlength="80" placeholder="local-tools"></label>
<div class="row"><div><label>Transport <select id="transport"><option value="stdio">Local process (stdio)</option><option value="streamable_http">Streamable HTTP</option></select></label></div>
<div><label><input id="enabled" type="checkbox" style="width:auto"> Enable profile (configuration only)</label></div></div>
<div id="stdio"><label>Executable <input id="command" placeholder="/usr/bin/python"></label>
<label>Arguments (one per line) <textarea id="args" rows="3"></textarea></label></div>
<div id="http" hidden><label>Endpoint (HTTPS; HTTP loopback only) <input id="endpoint" placeholder="https://localhost:8443/mcp"></label></div>
<label>Environment references (NAME=ENV_VARIABLE, one per line; values are never accepted)
<textarea id="env" rows="3" placeholder="SERVICE_TOKEN=AGENT_SERVICE_TOKEN"></textarea></label>
<label>Allowed tool names (one per line; grants are not changed by this page)
<textarea id="tools" rows="3" placeholder="list_items"></textarea></label>
<button id="save">Save profile</button>
</fieldset>
<h2>Configured servers</h2><section id="servers"></section>
<fieldset><legend>Live connection lifecycle</legend>
<p>These controls start or stop the configured server process/connection. Starting is an operator action and is subject to the backend executable/host allowlists. This does not grant any tool permission.</p>
<div class="row"><button id="lifecycle-refresh" type="button">Refresh live status</button><button id="reconcile" type="button">Reconcile enabled profiles</button></div>
<section id="live-status" aria-live="polite">Live status has not been loaded.</section>
</fieldset>
<script>
const $=id=>document.getElementById(id);
const status=(s)=>$('status').textContent=s;
$('transport').onchange=()=>{const local=$('transport').value==='stdio';$('stdio').hidden=!local;$('http').hidden=local;};
function lines(s){return s.split(/\\r?\\n/).map(x=>x.trim()).filter(Boolean);}
async function api(url,options={}){const r=await fetch(url,{...options,headers:{'content-type':'application/json',...(options.headers||{})}});const d=await r.json();if(!r.ok)throw Error(d.detail||'Request failed');return d;}
async function refresh(){try{const d=await api('/v1/mcp/servers');$('servers').replaceChildren(...d.servers.map(s=>{const el=document.createElement('div');el.className='entry';const h=document.createElement('strong');h.textContent=s.name+' · '+s.transport+(s.enabled?' · enabled profile':' · disabled');const detail=document.createElement('pre');detail.textContent=JSON.stringify({...s,env_refs:s.env_refs},null,2);const controls=document.createElement('div');controls.className='row';const start=document.createElement('button');start.textContent='Start connection';start.disabled=!s.enabled;start.onclick=()=>lifecycle('/v1/mcp/lifecycle/servers/'+encodeURIComponent(s.name)+'/start','Start requested for '+s.name);const stop=document.createElement('button');stop.textContent='Stop connection';stop.onclick=()=>lifecycle('/v1/mcp/lifecycle/servers/'+encodeURIComponent(s.name)+'/stop','Stop requested for '+s.name);controls.append(start,stop);const del=document.createElement('button');del.textContent='Remove profile';del.onclick=async()=>{if(!confirm('Remove configuration for '+s.name+'? Stop the connection first if it is running. Credentials are not revoked.'))return;try{await api('/v1/mcp/servers/'+encodeURIComponent(s.name),{method:'DELETE'});status('Profile removed.');refresh();refreshLifecycle();}catch(e){status(e.message);}};el.append(h,detail,controls,del);return el;}));if(!d.servers.length)$('servers').textContent='No server profiles configured.';await refreshLifecycle();}catch(e){status(e.message);}}
async function lifecycle(url,message){try{const d=await api(url,{method:'POST'});status(message+': '+(d.state||'completed'));await refreshLifecycle();}catch(e){status('Lifecycle operation failed: '+e.message);await refreshLifecycle();}}
async function refreshLifecycle(){try{const d=await api('/v1/mcp/lifecycle/status');const pre=document.createElement('pre');pre.textContent=JSON.stringify(d,null,2);$('live-status').replaceChildren(pre);}catch(e){$('live-status').textContent='Live status unavailable: '+e.message;}}
$('lifecycle-refresh').onclick=refreshLifecycle;
$('reconcile').onclick=()=>lifecycle('/v1/mcp/lifecycle/reconcile','Reconciliation completed');
$('save').onclick=async()=>{try{const transport=$('transport').value,env_refs={};for(const line of lines($('env').value)){const i=line.indexOf('=');if(i<1)throw Error('Environment reference must use NAME=ENV_VARIABLE');env_refs[line.slice(0,i).trim()]=line.slice(i+1).trim();}
const name=$('name').value.trim();const body={name,transport,enabled:$('enabled').checked,command:transport==='stdio'?$('command').value.trim():null,args:transport==='stdio'?lines($('args').value):[],endpoint:transport==='streamable_http'?$ ('endpoint').value.trim():null,env_refs,allowed_tools:lines($('tools').value)};
await api('/v1/mcp/servers/'+encodeURIComponent(name),{method:'PUT',body:JSON.stringify(body)});status('Saved. Not connected; no permissions granted.');refresh();}catch(e){status(e.message);}};
refresh();
</script></body></html>"""
