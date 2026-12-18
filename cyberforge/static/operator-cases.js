"use strict";

let operatorList=[], operatorOwner, operatorEpoch=0, operatorRetry;

async function operatorCatalog(){
  operatorList=await api("/operator-cases");
  operatorOptions();
}

function operatorOptions(){
  const rows=operatorList.filter(c=>c.level===$("operatorLevel").value);
  options("operatorCase",rows,c=>c.title+" · "+c.role,c=>c.case);
}
$("operatorLevel").onchange=operatorOptions;

function operatorRefresh(p){
  if(!p||p.id!==operatorOwner){
    operatorEpoch++;
    operatorOwner=p?.id;
    operatorRetry=null;
    $("estateStatus").textContent="";
    $("estateTarget").replaceChildren(new Option("Synthetic estate",""));
    $("operatorPanel").inert=false;
    for(const id of ["operatorStage","operatorMessage","operatorProgress","operatorAttempts"])$(id).replaceChildren();
  }
  $("estateStart").disabled=$("estateLoad").disabled=$("operatorStart").disabled=!p;
  $("operatorOpen").disabled=!p?.my_cases?.length;
  if(!p)return;
  const attempts=[...p.my_cases].reverse();
  options("operatorAttempts",attempts,r=>r.title+" · "+r.mode+" · "+r.state+" · "+r.id.slice(0,8),r=>r.id);
  const completed=attempts.filter(r=>r.state==="completed");
  const missed=new Map();
  for(const r of completed)for(const dimension of r.next)missed.set(dimension,(missed.get(dimension)||0)+1);
  const focus=[...missed].sort((a,b)=>b[1]-a[1])[0];
  const progress=$("operatorProgress");
  progress.replaceChildren();
  if(!completed.length)return;
  progress.append(el("p",completed.filter(r=>r.passed).length+" passed across "+completed.length+" submissions. "+
    (focus?"Practice "+humanKey(focus[0])+" next. Missed in "+focus[1]+" submissions.":"All assessed dimensions met."),"hint"));
  if(focus){
    const recommended={
      diagnosis:"unknown", logs:"logs", correlation:"silent", root_cause:"storm", security:"dependency",
      resolution:"replica", availability:"blackout", risk:"deadline", efficiency:"route",
      communication:"human", documentation:"backup"
    };
    const next=operatorList.find(item=>item.case===recommended[focus[0]]);
    if(next)progress.append(button("Select practice · "+next.title,"",()=>{
      $("operatorLevel").value=next.level;
      operatorOptions();
      $("operatorCase").value=next.case;
      $("operatorMode").value="practice";
      $("operatorStart").focus();
    }));
  }
  const details=el("details");
  details.append(el("summary","Progress by competency"),simpleTable(Object.keys(completed[0].points).map(k=>({
    competency:humanKey(k),met:completed.length-(missed.get(k)||0),submissions:completed.length
  })),["competency","met","submissions"]));
  progress.append(details);
}

function showOperatorCase(r){
  const root=$("operatorStage");
  root.replaceChildren();
  const heading=el("h3",r.title+" · "+r.role+" · "+r.mode);
  heading.tabIndex=-1;
  root.append(heading,el("p","T+"+r.minutes+" min · "+r.level+" · Simulated authority to "+r.authority,"hint"),
    notice(r.alert),simpleTable([{source:"Primary observation",event:r.signal},{source:"Cross-check",event:r.context}],["source","event"]));
  if(r.estate){
    const e=r.estate;
    root.append(el("h4",e.source+" · "+e.assets+" assets · "+e.version),
      notice(e.change+" · installed "+e.installed+" · running "+e.running+" · "+e.exposure),
      el("p","A source requires its target. A named group needs one available member. An empty group is mandatory.","hint"));
    if(e.dependencies.length)root.append(simpleTable(e.dependencies,["source_id","relation_type","target_id","group"]));
    else root.append(el("p","No dependent path established in the selected model."));
    if(e.omitted_links)root.append(notice(e.omitted_links+" additional links in the simulation. Review the full model in Impact.","warn"));
    if(e.predicted_down)root.append(el("p","Predicted downstream outage · "+(e.predicted_down.join(", ")||"none")+
      ". Reduced redundancy · "+(e.reduced.join(", ")||"none")));
  }
  if(r.history.length)root.append(simpleTable(r.history,["minute","kind","label","reason"]));
  if(r.state==="active"){
    const label=el("label",r.prompt),select=el("select");
    select.id="operatorAnswer";
    select.add(new Option("Choose a response",""));
    r.options.forEach((v,i)=>select.add(new Option(v,String(i))));
    label.append(select);
    const explanation=el("label","Why did you choose this response?");
    const reason=el("textarea");
    reason.id="operatorReason";reason.maxLength=500;reason.rows=2;
    explanation.append(reason);
    const bar=el("div",null,"actions");
    const decide=(action)=>operatorRequest("decisions",r,{action,version:r.version,
      ...(action==="choose"?{option:select.value===""?null:Number(select.value),reason:reason.value.trim()}:{})});
    const save=button(r.prompt==="Submit your handover"?"Submit assessment":"Record decision","primary",()=>decide("choose"));
    save.id="operatorSubmit";
    bar.append(save);
    if(r.mode==="practice"&&r.hint_count<3)bar.append(button("Ask for a hint","",()=>decide("hint")));
    bar.append(button("Abandon attempt","",()=>decide("abandon")));
    root.append(label,explanation,bar);
  }else if(r.state==="completed"){
    root.append(notice((r.passed?"Passed":"Needs review")+" · "+r.score+"/100 · "+r.outcome,r.passed?"ok":"warn"),
      el("p",r.contradiction),el("h4","Reference response"));
    const steps=el("ol");
    for(const text of r.solution)steps.append(el("li",text));
    root.append(steps,el("p","Alternative · "+r.alternative),
      simpleTable(Object.entries(r.points).map(([k,v])=>({dimension:humanKey(k),earned:v,maximum:r.possible[k]})),["dimension","earned","maximum"]),
      summarize(r.metrics),rawDetails(r,"Assessment record · "+r.rubric));
    if(r.reflection_topic)reflectionControl(root,r);
  }else root.append(notice("Incomplete attempt. No grade issued.","warn"));
  heading.focus();
}

async function operatorRequest(operation,r,data){
  if(!pid||pid!==project?.id||pid!==operatorOwner)return;
  const epoch=operatorEpoch, panel=$("operatorPanel"),msg=$("operatorMessage");
  const target=endpoint("/operator-cases")+(r?"/"+r.id:"")+(operation==="decisions"?"/decisions":"");
  try{
    panel.inert=true;
    msg.textContent="Loading…";
    let next;
    if(operation==="open")next=await api(target);
    else{
      const payload=JSON.stringify([target,data]);
      if(operatorRetry?.payload!==payload)operatorRetry={payload,key:Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-")};
      next=await api(target,"POST",{...data,key:operatorRetry.key});
    }
    if(epoch!==operatorEpoch||next.project!==pid||project?.id!==pid)return;
    operatorRetry=null;
    const index=project.my_cases.findIndex(x=>x.id===next.id);
    if(index<0)project.my_cases.push(next);
    else project.my_cases[index]=next;
    operatorRefresh(project);
    $("operatorAttempts").value=next.id;
    renderMetrics(project);renderActivity(project);renderChecklist(project);
    $("reportView").replaceChildren();$("reportPrint").disabled=true;
    msg.textContent="Attempt "+next.id.slice(0,8)+" · "+next.state;
    panel.inert=false;
    showOperatorCase(next);
  }catch(error){
    if(epoch===operatorEpoch)msg.textContent=error.message;
  }finally{
    if(epoch===operatorEpoch)panel.inert=false;
  }
}
$("operatorStart").onclick=()=>operatorRequest("start",null,{case:$("operatorCase").value,mode:$("operatorMode").value,revision:project.revision});
$("operatorOpen").onclick=()=>operatorRequest("open",{id:$("operatorAttempts").value});

$("estateStart").onclick=()=>operatorRequest("start",null,{case:"estate",estate_level:$("operatorLevel").value,
  mode:$("operatorMode").value,target:$("estateTarget").value||null,revision:project.revision});
$("estateLoad").onclick=()=>loadEstateTargets();
async function loadEstateTargets(finding){
  const epoch=operatorEpoch;
  try{
    const rows=await api(endpoint("/operator-cases/targets"));
    if(epoch!==operatorEpoch)return;
    const select=$("estateTarget");
    select.replaceChildren(new Option("Synthetic estate",""),...rows.map(r=>
      new Option(r.asset+" · "+r.advisory+" · "+r.product+" "+r.version+" → "+r.fixed,r.key)));
    if(finding){
      const matches=rows.filter(r=>r.asset===finding.asset_id&&r.advisory===finding.advisory_id&&
        r.product===finding.product&&r.version===finding.version&&r.fixed===finding.fixed_version);
      if(matches.length!==1){
        message("Candidate changed or ambiguous. Refresh Exposure and retry.",true);
        return;
      }
      select.value=matches[0].key;
      $("estatePractice").open=true;
      go("exercises","estatePractice");
      select.focus();
    }else if(rows.length)select.selectedIndex=1;
    $("estateStatus").textContent=rows.length?rows.length+" candidate updates available.":
      "No exact candidates with a distinct fixed version. Review Exposure or use the synthetic estate.";
  }catch(error){
    if(epoch===operatorEpoch){
      $("estateStatus").textContent=error.message;
      if(finding)message(error.message,true);
    }
  }
}

async function reflectionControl(root,run){
  const area=el("div"),epoch=operatorEpoch;
  root.append(area);
  try{
    const rows=(await api(endpoint("/ai-providers"))).filter(p=>p.id!=="legacy");
    if(!rows.length||epoch!==operatorEpoch||!area.isConnected)return;
    const label=el("label","Optional reflection provider"),provider=el("select");
    for(const row of rows)provider.add(new Option(row.label+" · "+row.model,row.id));
    label.append(provider);
    const confirm=el("label"),consent=el("input");
    consent.type="checkbox";
    confirm.append(consent," Share only the competency “"+run.reflection_topic+"” and predefined questions with this provider.");
    const output=el("p");
    output.setAttribute("role","status");
    const ask=el("button","Choose a reflection question");
    ask.type="button";
    ask.disabled=true;
    consent.onchange=()=>{ask.disabled=!consent.checked};
    provider.onchange=()=>{consent.checked=false;ask.disabled=true;output.textContent=""};
    ask.onclick=async()=>{
      if(!consent.checked||!area.isConnected||epoch!==operatorEpoch)return;
      const body={provider:provider.value,consent:true};
      consent.checked=false;
      ask.disabled=consent.disabled=provider.disabled=true;
      output.textContent="Selecting…";
      try{
        const result=await api(endpoint("/operator-cases/"+run.id+"/reflection"),"POST",body);
        output.textContent=result.question+" ("+result.source+")";
      }catch{output.textContent="Question unavailable. Your assessment is unchanged."}
      finally{consent.disabled=provider.disabled=false}
    };
    area.append(label,confirm,ask,output);
  }catch{area.textContent="Optional question selection unavailable. Your debrief is complete."}
}
