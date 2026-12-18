"use strict";
// All persistence is project-side. Never reuse a response across project changes.
let flowRun=null, flowOwner=null, flowRequest=null, flowEpoch=0;

function flowRefresh(p){
  if(!p||p.id!==flowOwner){
    flowOwner=p?.id;
    flowEpoch++;
    flowRun=flowRequest=null;
    $("flowStage").hidden=true;
    $("flowReason").value=$("flowMessage").textContent="";
    for(const id of ["flowStatus","flowDiff","flowEvidence","flowRuns","flowOther","flowCheckpoint","flowApp","flowDB","flowFW"])$(id).replaceChildren();
    $("flowSource").value="sample";
    $("flowSelection").hidden=true;
    $("flowPanel").inert=false;
  }
  $("flowStart").disabled=!p;
  $("flowOpen").disabled=!p?.my_flows?.length;
  if(!p)return;
  for(const [id,types] of [["flowApp",["application","service","server"]],["flowDB",["database","server"]],["flowFW",["firewall"]]]){
    options(id,p.assets.filter(a=>types.includes(a.type)),a=>a.hostname+" · "+a.asset_id,a=>a.asset_id);
  }
  const runs=[...(p.my_flows||[])].reverse();
  const label=r=>r.id.slice(0,8)+" · "+r.state+" · "+r.time+"s · "+r.spec.source;
  options("flowRuns",runs,label,r=>r.id);
  if(!flowRun)return;
  const others=runs.filter(r=>r.id!==flowRun.id&&r.spec_digest===flowRun.spec_digest);
  options("flowOther",others,label,r=>r.id);
  $("flowCompare").disabled=!others.length;
  renderFlow(flowRun);
}

function renderFlow(r){
  $("flowStage").hidden=false;
  const s=r.spec,m=r.metrics,a=s.assets,stale=s.revision!==project.revision;
  const status=$("flowStatus");
  status.replaceChildren(el("h3","Run "+r.id.slice(0,8)+" · "+r.state+" · T+"+r.time+"s"),
    el("p",a.app+" → "+a.firewall+" → "+a.database+" · TCP 5432","flow-path"),
    el("p",(s.source==="sample"?"Synthetic sample":"Project selection")+" · Dependency "+s.dependency+
      " · Seed "+s.seed+" · Block at "+s.delay+"s for "+s.duration+"s. "+s.assumptions,"hint"));
  if(r.parent)status.append(el("p","Branched from "+r.parent.id.slice(0,8)+" at checkpoint "+r.parent.checkpoint+" · "+r.parent.reason));
  if(stale)status.append(notice("Historical inventory. You can still verify replay or start a new run.","warn"));
  if(r.coverage)status.append(notice(r.coverage.reason,"warn"));
  const grid=el("div",null,"metrics");
  for(const [name,value,alert] of [["Application",r.services[a.app],r.services[a.app]!=="UP"],
    ["Firewall rule",m.policy,m.policy==="deny"],["Connection",m.connection,m.connection==="failed"],
    ["Pool",m.pool,m.pool==="exhausted"],["Waiting",m.waiting],["Errors",m.errors],["Alert",m.alert==null?null:m.alert?"Open":"Clear",m.alert]]){
    const box=el("div",name,"metric"+(alert?" alert":""));
    box.append(el("strong",value??"Unknown"));
    grid.append(box);
  }
  status.append(grid);
  const event=r.log.at(-1);
  status.append(notice("Latest event · "+humanKey(event.kind)+" at "+event.target+
    (r.state==="running"?" · Next event at T+"+r.pending[0].t+"s. Enter a rationale for each decision.":
      r.state==="completed"?" · Modeled recovery complete. Unscored practice.":" · Incomplete attempt."),
    r.state==="completed"?"ok":""));
  $("flowActions").hidden=stale||r.state!=="running";
  $("flowRestore").disabled=m.policy!=="deny";
  const checkpoints=r.decisions.map((d,i)=>({...d,i})).filter(d=>d.state==="running");
  options("flowCheckpoint",checkpoints,d=>"#"+d.i+" · "+d.t+"s · "+humanKey(r.log[d.through-1].kind),d=>d.i);
  $("flowBranch").disabled=stale||!checkpoints.length;
  const rows=r.log.map(e=>{
    const d=r.decisions.find(x=>x.through>=e.seq);
    return {seq:e.seq,seconds:e.t,event:humanKey(e.kind),target:e.target,cause:e.cause??"—",
      waiting:e.metrics?.waiting??"—",decision:humanKey(d.action),reason:d.reason};
  });
  $("flowEvidence").replaceChildren(el("h3","Modeled event history"),
    simpleTable(rows,["seq","seconds","event","target","cause","waiting","decision","reason"]),
    rawDetails(r,"Pinned inputs, service intervals and evidence"));
}

$("flowSource").addEventListener("change",()=>{$("flowSelection").hidden=$("flowSource").value==="sample"});

function flowButton(id,action){
  $(id).addEventListener("click",async()=>{
    const epoch=flowEpoch,owner=pid;
    const valid=()=>owner===pid&&epoch===flowEpoch&&project?.id===owner;
    if(!owner||!valid())return;
    const panel=$("flowPanel"),msg=$("flowMessage"),r=flowRun;
    let focusReason=false;
    try{
      panel.inert=true;
      msg.textContent="Working…";
      $("flowDiff").replaceChildren();
      const path=endpoint("/flows"),url=r?path+"/"+r.id:null;
      if(action==="replay"){
        const result=await api(url+"/replay");
        if(valid())msg.textContent="Replay matched all "+result.events+" events and service intervals.";
        return;
      }
      if(action==="compare"){
        const result=await api(url+"/compare/"+$("flowOther").value);
        if(!valid())return;
        msg.textContent=result.identical?"Identical modeled outcomes.":"First difference after "+result.shared_events+" shared events.";
        $("flowDiff").append(simpleTable(result.runs.map(x=>({run:x.id.slice(0,8),state:x.state,
          seconds:x.time,errors:x.metrics.errors,waiting:x.metrics.waiting,
          divergence:x.first_difference?humanKey(x.first_difference.kind)+" at "+x.first_difference.t+"s":"—"})),
          ["run","state","seconds","errors","waiting","divergence"]));
        return;
      }
      let next;
      if(action==="open"){
        next=await api(path+"/"+$("flowRuns").value);
      }else{
        const reason=$("flowReason").value.trim();
        if(!reason){focusReason=true;throw Error("Enter your decision rationale first.")}
        const body={reason,revision:project.revision};
        if(action==="start"){
          body.seed=$("flowSeed").valueAsNumber;
          body.delay=$("flowDelay").valueAsNumber;
          body.duration=$("flowDuration").valueAsNumber;
          if($("flowSource").value==="project"){
            body.selection={app:$("flowApp").value,database:$("flowDB").value,firewall:$("flowFW").value};
            if(Object.values(body.selection).includes(""))throw Error("Select an application, a database and a firewall, or use the sample.");
          }
        }else{
          Object.assign(body,{version:r.version,action});
          if(action==="branch")body.checkpoint=Number($("flowCheckpoint").value);
        }
        const target=action==="start"?path:url+"/decisions",signature=JSON.stringify([target,body]);
        // A lost response must not schedule a second run on retry.
        if(flowRequest?.signature!==signature){
          const key=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,"0")).join("");
          flowRequest={signature,key};
        }
        next=await api(target,"POST",{...body,key:flowRequest.key});
      }
      if(!valid())return;
      const runs=project.my_flows;
      const index=runs.findIndex(x=>x.id===next.id);
      if(index===-1)runs.push(next);
      else runs[index]=next;
      flowRun=next;
      flowRequest=null;
      $("flowReason").value="";

      flowRefresh(project);
      $("flowRuns").value=next.id;
      renderActivity(project);
      renderMetrics(project);
      $("reportView").replaceChildren();
      $("reportPrint").disabled=true;
      msg.textContent=action==="open"?"Saved run opened.":"Saved checkpoint "+next.version+".";
    }catch(error){
      if(valid())msg.textContent=error.message;
    }finally{
      if(valid()){
        panel.inert=false;
        $(focusReason?"flowReason":id).focus({preventScroll:true});
      }
    }
  });
}

for(const action of ["start","open","step","restore","finish","cancel","branch","replay","compare"]){
  flowButton("flow"+humanKey(action),action);
}
