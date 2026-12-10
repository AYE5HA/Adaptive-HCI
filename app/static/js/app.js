const $ = (id) => document.getElementById(id);
const researchMode = document.body.dataset.page === "research";
let activeSession = null;
let pollTimer = null;

async function api(path, body) {
  const response = await fetch(path, {method: body ? "POST" : "GET", headers: body ? {"Content-Type":"application/json"} : {}, body: body ? JSON.stringify(body) : undefined});
  const data = await response.json();
  if (!response.ok) { const detail=data.detail; if(detail&&typeof detail==="object"){const diag=detail.diagnostics||{};const providerError=diag.provider_error?` ${diag.provider_error}`:"";const status=diag.http_status?` (HTTP ${diag.http_status})`:"";const call=diag.call_id?` Call ${diag.call_id}.`:"";throw new Error(`${detail.message||"Request failed."}${providerError}${status}.${call}`);} throw new Error(detail || "Request failed"); }
  return data;
}
function showError(message) { $("error").textContent = message; $("error").hidden = false; }
function clearError() { $("error").hidden = true; }
function renderSession(session) {
  activeSession = session;
  $("workspace").hidden = false;
  $("status").textContent = session.status.replaceAll("_", " ");
  const spec = session.analysis;
  if (researchMode) {
    $("analysis").replaceChildren();
    const cards = [["Ambiguity", spec.ambiguity, spec.critical_missing_fields.length ? `Critical details missing: ${spec.critical_missing_fields.join(", ")}` : "No critical details missing."], ["Complexity", spec.complexity.label, `Rubric score ${spec.complexity.score} of 3.`], ["Default view", session.view, `Routing cell ${session.matrix_cell}.`]];
    for (const [title, value, note] of cards) { const card=document.createElement("div"); card.className="analysis-card"; const strong=document.createElement("strong"); strong.textContent=`${title}: ${value}`; const p=document.createElement("p"); p.textContent=note; card.append(strong,p); $("analysis").append(card); }
    $("diagnostic-data").textContent = JSON.stringify({runtime_prediction: spec, scenario_id: session.scenario_id, interface_condition: session.interface_condition, clarification_condition: session.clarification_condition, gold:session.research_gold, cell_rationale:session.research_cell_rationale}, null, 2);
  } else {
    $("task-summary").textContent = spec.goals?.join(" · ") || session.prompt;
  }
  $("assumptions").textContent = session.assumptions.length ? `Assumptions: ${session.assumptions.join("; ")}` : "";
  if (session.clarification_card && !session.clarification) renderClarification(session.clarification_card);
  else { $("clarification").hidden = true; $("execution").hidden = false; renderPlan(session.plan); }
  if (session.revision) renderRevision(session.revision);
  if (session.error) showError(session.error.message || "The task could not be completed.");
  scheduleSessionPoll();
}
function renderClarification(card) {
  const root=$("clarification"); root.replaceChildren(); root.hidden=false; $("execution").hidden=true;
  const title=document.createElement("h3"); title.textContent=card.title; root.append(title);
  if(card.question){const question=document.createElement("p");question.textContent=card.question;root.append(question);}
  const form=document.createElement("form"); form.id="clarification-form";
  for (const field of card.fields) {
    const group=document.createElement("fieldset"); group.className="choice-group";
    const legend=document.createElement("legend"); legend.textContent=field.field.replaceAll("_"," "); group.append(legend);
    for (const option of field.options) { const label=document.createElement("label"); label.className="choice-option"; const input=document.createElement("input"); input.type="radio"; input.name=field.field; input.value=option; label.append(input,document.createTextNode(option)); group.append(label); }
    if (field.custom_allowed) { const custom=document.createElement("input"); custom.type="text"; custom.placeholder="Or enter a custom answer"; custom.setAttribute("aria-label",`Custom answer for ${field.field}`); custom.dataset.customField=field.field; group.append(custom); }
    form.append(group);
  }
  const answer=document.createElement("button"); answer.type="submit"; answer.className="primary"; answer.textContent="Continue";
  const skip=document.createElement("button"); skip.type="button"; skip.className="secondary"; skip.textContent=card.skip_label; skip.addEventListener("click",()=>submitClarification(true));
  form.append(answer,skip); root.append(form);
  form.addEventListener("submit",async e=>{e.preventDefault(); const answers={}; for(const field of card.fields){const custom=form.querySelector(`[data-custom-field="${CSS.escape(field.field)}"]`);const selected=form.querySelector(`input[name="${CSS.escape(field.field)}"]:checked`);const val=custom?.value.trim()||selected?.value;if(val)answers[field.field]=val;} await submitClarification(false,answers);});
}
async function submitClarification(skipped,answers={}) { try {clearError(); renderSession(await api(`/api/sessions/${activeSession.id}/clarify`,{skipped,answers}));}catch(e){showError(e.message);} }
function renderPlan(plan) {
  const list=$("steps"); list.replaceChildren();
  const automatic=!researchMode && activeSession.entrypoint === "assistant";
  if (!plan) { $("next-step").hidden=automatic; return; }
  const visibleSteps=activeSession.view==="structured"?plan.steps:[plan.steps.find(step=>step.status==="pending")||plan.steps.at(-1)];
  for(const step of visibleSteps){const li=document.createElement("li");li.className=step.status==="completed"?"done":"";const strong=document.createElement("strong");strong.textContent=`${step.id.replace("step_","Step ")}: ${step.description}`;li.append(strong);const meta=document.createElement("p");meta.className="step-meta";meta.textContent=`Progress: ${plan.steps.filter(s=>s.status==="completed").length} of ${plan.steps.length} steps${activeSession.view==="structured"&&step.depends_on.length?` · After ${step.depends_on.join(", ")}`:""}`;li.append(meta);if(step.output_summary){const result=document.createElement("p");result.className="step-result";result.textContent=step.output_summary;li.append(result);}list.append(li);}
  const incomplete=plan.steps.some(s=>s.status!=="completed");
  $("next-step").hidden=automatic ? activeSession.status!=="paused_at_boundary" : !incomplete;
  $("next-step").textContent=automatic?"Continue task":"Continue to next step";
  $("pause").hidden=automatic ? !["running","paused_at_boundary"].includes(activeSession.status) : !incomplete;
  if (automatic) {
    $("pause-note").hidden=activeSession.status!=="running";
    if (activeSession.pause_requested) $("pause-note").textContent="Pause requested. The current step will finish before the task pauses.";
    const revisionBox=$("revision-box");
    if (activeSession.status==="paused_at_boundary" || activeSession.pause_requested) revisionBox.hidden=false;
    $("apply-revision").disabled=activeSession.status!=="paused_at_boundary";
  }
  document.querySelectorAll("[data-view]").forEach(button=>{button.hidden=button.dataset.view===activeSession.view;});
  if(researchMode){const tags=[...new Set(plan.steps.flatMap(s=>s.constraint_tags))]; const tagSelect=$("revision-tags"); tagSelect.replaceChildren(); for(const tag of tags){const option=document.createElement("option");option.value=tag;option.textContent=tag;tagSelect.append(option);}}
}
function renderRevision(revision) { const box=$("revision-summary");box.hidden=false;box.replaceChildren();const h=document.createElement("h3");h.textContent=revision.fallback?"Full regeneration used":"Revision applied";box.append(h);if(researchMode){const p=document.createElement("p");p.textContent=revision.fallback?"The change could not be safely mapped to known tags; the full plan was regenerated.":`Regenerated ${revision.regenerated.length} step(s); preserved ${revision.preserved.length}.`;box.append(p);const ul=document.createElement("ul");for(const [name,ids] of [["Preserved",revision.preserved],["Regenerated",revision.regenerated],["Directly affected",revision.directly_affected]]){const li=document.createElement("li");li.textContent=`${name}: ${ids.join(", ")||"none"}`;ul.append(li);}box.append(ul);}else{const p=document.createElement("p");p.textContent="Your updated request has been applied.";box.append(p);}}
function wireSessionActions() {
  $("next-step").addEventListener("click",async()=>{const button=$("next-step");button.disabled=true;button.textContent="Continuing…";try{clearError();const action=!researchMode&&activeSession.entrypoint==="assistant"?"resume":"steps/next";renderSession(await api(`/api/sessions/${activeSession.id}/${action}`,{}));}catch(e){showError(e.message);}finally{button.disabled=false;button.textContent=researchMode?"Continue to next step":"Continue task";}});
  document.querySelectorAll("[data-view]").forEach(button=>button.addEventListener("click",async()=>{try{renderSession(await api(`/api/sessions/${activeSession.id}/view`,{view:button.dataset.view}));}catch(e){showError(e.message);}}));
  $("pause").addEventListener("click",async()=>{$("revision-box").hidden=false;$("revision-text").focus();try{if(!researchMode){renderSession(await api(`/api/sessions/${activeSession.id}/pause`,{}));}else{await api(`/api/sessions/${activeSession.id}/events`,{kind:"pause_requested",details:{}});}}catch(e){showError(e.message);}});
  $("apply-revision").addEventListener("click",async()=>{try{const change_request=$("revision-text").value.trim();if(!change_request)throw new Error("Describe the change before continuing.");const body={change_request};if(researchMode){const changed_constraint_tags=[...$("revision-tags").selectedOptions].map(x=>x.value);body.changed_constraint_tags=changed_constraint_tags;body.updated_constraints={};body.mapping_confident=changed_constraint_tags.length>0;body.strategy=$("revision-strategy").value;}renderSession(await api(`/api/sessions/${activeSession.id}/revise`,body));}catch(e){showError(e.message);}});
}
function scheduleSessionPoll() {
  if (!activeSession || activeSession.status!=="running") { if(pollTimer){clearTimeout(pollTimer);pollTimer=null;} return; }
  if (pollTimer) return;
  pollTimer=setTimeout(async()=>{pollTimer=null;try{renderSession(await api(`/api/sessions/${activeSession.id}`));}catch(e){showError(e.message);}},350);
}
async function initAssistant() {
  $("task-form").addEventListener("submit",async e=>{e.preventDefault();const prompt=$("task").value.trim();if(!prompt){showError("Enter a task first.");return;}clearError();const button=$("start");button.disabled=true;button.textContent="Preparing your task…";try{renderSession(await api("/api/sessions",{prompt}));}catch(e){showError(e.message);}finally{button.disabled=false;button.textContent="Start task";}});
  wireSessionActions();
}
async function initResearch() {
  try {const data=await api("/api/research/scenarios");for(const item of data.scenarios){const option=document.createElement("option");option.value=item.id;option.textContent=`${item.id} · ${item.title} (${item.cell.replaceAll("_"," + ")})`;option.dataset.scenario=JSON.stringify(item);$("scenario").append(option);}} catch(e){showError(e.message);}
  $("scenario").addEventListener("change",e=>{const item=e.target.selectedOptions[0]?.dataset.scenario;if(!item)return;const scenario=JSON.parse(item);$("task").value=scenario.initial_prompt;$("scenario-details").textContent=`Gold: ${scenario.gold.ambiguity} ambiguity · ${scenario.gold.complexity} complexity · ${scenario.gold.interface} interface. ${scenario.cell_rationale}`;});
  $("start").addEventListener("click",async()=>{const prompt=$("task").value.trim();if(!prompt){showError("Enter a task first.");return;}clearError();try{renderSession(await api("/api/research/sessions",{prompt,scenario_id:$("scenario").value||null,interface_condition:$("interface-condition").value,clarification_condition:$("clarification-condition").value}));}catch(e){showError(e.message);}});
  $("run-evaluation").addEventListener("click",async()=>{const button=$("run-evaluation");button.disabled=true;$("evaluation-status").textContent="Running deterministic mock comparisons…";try{const result=await api("/api/research/evaluations",{hypothesis:$("hypothesis").value});$("evaluation-status").textContent=`Completed ${result.hypothesis}: ${result.record_count} scenario records.`;const box=$("evaluation-result");box.hidden=false;box.textContent=`Run ${result.run_id} · ${result.conditions.join(", ")}`;await refreshRuns();}catch(e){$("evaluation-status").textContent="Evaluation could not be completed.";showError(e.message);}finally{button.disabled=false;}});
  $("refresh-runs").addEventListener("click",refreshRuns);
  wireSessionActions();
}
async function refreshRuns(){try{const result=await api("/api/evaluation/runs");const list=$("recent-runs");list.replaceChildren();for(const row of result.runs){const li=document.createElement("li");const label=document.createElement("span");label.textContent=`${row.run_id} · ${row.provider} · ${row.record_count} records `;li.append(label);for(const [format,title] of [["jsonl","JSONL"],["summary","Summary"],["results","Results"],["calls","Call ledger"],["manifest","Manifest"],["allocation","Allocation"],["comparisons","Metrics CSV"],["chart","Chart"],["review","Blind review"],["key","Condition key"]]){const link=document.createElement("a");link.href=`/api/evaluation/runs/${encodeURIComponent(row.run_id)}/export?format=${format}`;link.textContent=title;link.className="export-link";li.append(link);}list.append(li);}if(!result.runs.length){const li=document.createElement("li");li.textContent="No evaluation records stored yet.";list.append(li);}}catch(e){showError(e.message);}}
document.addEventListener("DOMContentLoaded",()=>researchMode?initResearch():initAssistant());