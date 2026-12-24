"""Small, authenticated browser inbox for pending operator approvals.

Uses a dependency-free HTML client. All dynamic values are rendered with
textContent (never innerHTML); state-changing requests use the session-bound
CSRF token exposed by the approval API.
"""
from __future__ import annotations

import secrets
from typing import Callable

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from agent_platform.web.approvals import ApprovalSession


_INBOX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Agent Platform · Approvals</title>
<style>
:root{color-scheme:light dark;font:16px system-ui,sans-serif}
body{max-width:900px;margin:3rem auto;padding:0 1rem;line-height:1.5}
header{display:flex;align-items:center;justify-content:space-between;gap:1rem}
h1{font-size:1.7rem}.muted{opacity:.72}.item{border:1px solid #8888;border-radius:12px;padding:1rem;margin:1rem 0}
.meta{font: .85rem ui-monospace,monospace;overflow-wrap:anywhere}
.actions{display:flex;gap:.75rem;margin-top:1rem}
button{padding:.6rem 1rem;border-radius:8px;border:1px solid #888;cursor:pointer}
button:disabled{opacity:.5;cursor:wait}button.approve{font-weight:650}
#status{min-height:1.5rem}.danger{color:#d65b5b}
</style>
</head>
<body>
<header><h1>Pending approvals</h1><button id="refresh" type="button">Refresh</button></header>
<p class="muted">Review each proposed external action before authorizing it. Approval is bound to the exact action and arguments recorded by the server.</p>
<p id="status" role="status" aria-live="polite">Loading approvals…</p>
<main id="items" aria-label="Pending approvals"></main>
<script nonce="__CSP_NONCE__">
"use strict";
const root=document.getElementById("items");
const statusNode=document.getElementById("status");
let csrf="";
let nextCursor=null;
let loading=false;
function node(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e;}
async function request(path,options={}){
 const response=await fetch(path,{credentials:"same-origin",...options});
 if(!response.ok){const body=await response.json().catch(()=>({}));throw new Error(body.detail||("Request failed ("+response.status+")"));}
 return response.status===204?null:response.json();
}
function render(items,append=false){
 if(!append)root.replaceChildren();
 if(!items.length&&!append){root.append(node("p","No pending approvals."));return;}
 for(const item of items){
  const card=node("article",undefined,"item");
  card.append(node("h2",item.tool_name||"Tool action"));
  card.append(node("p","Server: "+(item.server_id||"unknown")));
  card.append(node("p","Risk: "+(item.risk||"write")));
  card.append(node("p","Expires: "+(item.expires||"not available"),"meta"));
  card.append(node("p","Ticket: "+(item.ticket||""),"meta"));
  const actions=node("div",undefined,"actions");
  let decisionPending=false;
  const decisionButtons=[];
  for(const [label,action,cls] of [["Approve","approve","approve"],["Reject","reject",""]]){
   const button=node("button",label,cls);button.type="button";
   decisionButtons.push(button);
   button.addEventListener("click",async()=>{
    if(decisionPending)return;
    decisionPending=true;
    for(const control of decisionButtons)control.disabled=true;
    statusNode.textContent=label+"ing…";
    try{
     await request("/api/v1/approvals/"+action,{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":csrf},body:JSON.stringify({ticket:item.ticket})});
     card.remove();
     statusNode.textContent="Decision recorded.";
     await load();
    }
    catch(error){
     statusNode.textContent=error.message;
     decisionPending=false;
     for(const control of decisionButtons)control.disabled=false;
    }
   });
   actions.append(button);
  }
  card.append(actions);root.append(card);
 }
 const oldMore=document.getElementById("load-more");
 if(oldMore)oldMore.remove();
 if(nextCursor){
  const more=node("button","Load more approvals");more.id="load-more";more.type="button";
  more.addEventListener("click",()=>load(true));root.append(more);
 }
}
async function load(more=false){
 if(loading)return;
 loading=true;
 const moreButton=document.getElementById("load-more");
 if(moreButton)moreButton.disabled=true;
 document.getElementById("refresh").disabled=true;
 statusNode.textContent="Loading approvals…";
 try{
  const token=more?{token:csrf}:await request("/api/v1/approvals/csrf");
  const query=new URLSearchParams({limit:"100"});
  if(more&&nextCursor){query.set("after_expires",String(nextCursor.after_expires));query.set("after_ticket",nextCursor.after_ticket);}
  const data=await request("/api/v1/approvals?"+query.toString());
  csrf=token.token;nextCursor=data.next||null;render(data.items||[],more);
  statusNode.textContent=(root.querySelectorAll(".item").length)+" pending approval(s) loaded.";
 }catch(error){
  statusNode.textContent=error.message;
  // A failed later page must not erase already-rendered approvals. Keep the
  // cursor so the operator can retry; only initial-load failures clear state.
  if(!more)root.replaceChildren();
 }finally{
  loading=false;
  document.getElementById("refresh").disabled=false;
  const retryButton=document.getElementById("load-more");
  if(retryButton)retryButton.disabled=false;
 }
}
document.getElementById("refresh").addEventListener("click",load);
load();
</script>
</body></html>"""


def create_approval_inbox_router(
    *, session_dependency: Callable[..., ApprovalSession],
) -> APIRouter:
    """Mount the inbox at /approvals; authentication is delegated to the host."""
    router = APIRouter(tags=["approval-inbox"])

    @router.get("/approvals", response_class=HTMLResponse)
    def approval_inbox(
        _session: ApprovalSession = Depends(session_dependency),
    ) -> HTMLResponse:
        nonce = secrets.token_urlsafe(24)
        html = _INBOX_HTML.replace("__CSP_NONCE__", nonce)
        return HTMLResponse(
            html,
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": (
                    "default-src 'none'; "
                    f"script-src 'nonce-{nonce}'; "
                    "style-src 'unsafe-inline'; "
                    "connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"
                ),
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
            },
        )

    return router
