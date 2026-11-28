"use strict";
/* Read-only dependency map. Zones are columns ordered so dependents sit left of
   their prerequisites; a simulated outage colors failed and affected assets. */
const CyberGraph=(()=>{
  const ns="http://www.w3.org/2000/svg";
  const LIMIT=150;
  let selectedId="";
  function svg(tag,attrs={},text){let el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;return el}
  function heights(assets,relationships){
    const prereq=new Map(assets.map(a=>[a.asset_id,[]]));
    for(const r of relationships)if(r.relation_type==="depends_on"&&prereq.has(r.source_id)&&prereq.has(r.target_id))prereq.get(r.source_id).push(r.target_id);
    const memo=new Map(),active=new Set();
    function h(id){if(memo.has(id))return memo.get(id);if(active.has(id))return 0;active.add(id);let v=0;for(const t of prereq.get(id)||[])v=Math.max(v,1+h(t));active.delete(id);memo.set(id,v);return v}
    for(const a of assets)h(a.asset_id);
    return memo;
  }
  function render(root,project,zone,search,onSelect,impact){
    root.replaceChildren();
    const term=search.trim().toLowerCase();
    const all=project.assets.filter(a=>(zone==="All zones"||a.zone===zone)&&(!term||[a.hostname,a.asset_id].some(x=>x.toLowerCase().includes(term))));
    const assets=all.slice(0,LIMIT);
    if(!assets.length){const p=document.createElement("p");p.textContent=project.assets.length?"No assets match this filter.":"Import assets and dependencies to see the map.";root.append(p);return}
    if(all.length>LIMIT){const p=document.createElement("p");p.textContent="Showing "+LIMIT+" of "+all.length+" matching assets. Filter by zone or name to see the rest.";root.append(p)}
    const failed=new Set(impact?.failed||[]),affected=new Set(impact?.affected||[]),reduced=new Set((impact?.redundancy?.reduced||[]).map(x=>x.asset_id)),active=failed.size>0;
    const height=heights(project.assets,project.relationships);
    const groups=new Map();
    for(const a of assets){if(!groups.has(a.zone))groups.set(a.zone,[]);groups.get(a.zone).push(a)}
    const mean=items=>items.reduce((s,a)=>s+(height.get(a.asset_id)||0),0)/items.length;
    const zones=[...groups.entries()].sort((x,y)=>mean(y[1])-mean(x[1])||x[0].localeCompare(y[0]));
    for(const [,items] of zones)items.sort((a,b)=>(height.get(b.asset_id)||0)-(height.get(a.asset_id)||0)||b.criticality-a.criticality||a.hostname.localeCompare(b.hostname));
    // Within a column, walk dependency chains depth-first so each asset sits just above its prerequisites.
    const prereqs=new Map();
    for(const r of project.relationships)if(r.relation_type==="depends_on"){if(!prereqs.has(r.source_id))prereqs.set(r.source_id,[]);prereqs.get(r.source_id).push(r.target_id)}
    for(const zone of zones){
      const items=zone[1],inZone=new Map(items.map(a=>[a.asset_id,a])),rank=new Map(items.map((a,i)=>[a.asset_id,i])),ordered=[],seen=new Set();
      const visit=a=>{if(seen.has(a.asset_id))return;seen.add(a.asset_id);ordered.push(a);for(const t of (prereqs.get(a.asset_id)||[]).filter(t=>inZone.has(t)).sort((x,y)=>rank.get(x)-rank.get(y)))visit(inZone.get(t))};
      for(const a of items)visit(a);
      zone[1]=ordered;
    }
    const fit=root.clientWidth?Math.floor((root.clientWidth-24)/zones.length):230;
    const colW=Math.max(204,Math.min(240,fit)),rowH=64,width=Math.max(720,zones.length*colW+20),tallest=Math.max(...zones.map(([,g])=>g.length));
    const H=Math.max(220,tallest*rowH+70);
    const view=svg("svg",{viewBox:"0 0 "+width+" "+H,width,height:H,role:"group","aria-label":"Dependency map, "+assets.length+" assets"+(active?", outage simulation shown":"")});
    const defs=svg("defs");
    for(const [id,cls] of [["cfArrow","arrow"],["cfArrowHot","arrow-hot"]]){const m=svg("marker",{id,markerWidth:8,markerHeight:8,refX:7,refY:4,orient:"auto"});m.append(svg("path",{d:"M0 0 L8 4 L0 8 Z",class:cls}));defs.append(m)}
    view.append(defs);
    const points=new Map();
    zones.forEach(([name,items],index)=>{
      const x=10+index*colW;
      view.append(svg("rect",{x,y:8,width:colW-14,height:H-16,rx:3,class:"zone"}),svg("text",{x:x+12,y:30,class:"zone-label"},name.slice(0,26)));
      items.forEach((a,i)=>points.set(a.asset_id,{x:x+(colW-14)/2,y:66+i*rowH,a}));
    });
    const edges=svg("g");view.append(edges);
    for(const r of project.relationships){
      const a=points.get(r.source_id),b=points.get(r.target_id);if(!a||!b)continue;
      const hot=active&&r.relation_type==="depends_on"&&affected.has(r.source_id)&&affected.has(r.target_id);
      const dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)||1,sx=Math.abs(dx)>1?Math.sign(dx)*92:0,sy=Math.abs(dx)>1?0:Math.sign(dy)*22;
      const x1=sx?a.x+sx:a.x+dx/len*25,y1=sy?a.y+sy:a.y+dy/len*25,x2=sx?b.x-sx-Math.sign(dx)*4:b.x-dx/len*28,y2=sy?b.y-sy-Math.sign(dy)*4:b.y-dy/len*28;
      const attrs={class:"edge"+(r.relation_type==="depends_on"?(r.group?" grp":""):" ctx")+(hot?" hot":""),"marker-end":hot?"url(#cfArrowHot)":"url(#cfArrow)"};
      // In one column, a straight edge that skips rows would pass behind the nodes between and suggest a chain
      // that does not exist; route it as a curve along the right side of the column instead.
      const skipped=sx?0:Math.round(Math.abs(dy)/rowH)-1;
      const ex=a.x+92,off=12+3*Math.min(skipped-1,3);
      const line=skipped>0?svg("path",{...attrs,d:"M"+ex+" "+a.y+" C"+(ex+off)+" "+a.y+" "+(ex+off)+" "+b.y+" "+(ex+3)+" "+b.y}):svg("line",{x1,y1,x2,y2,...attrs});
      if(r.group)line.append(svg("title",{},"Redundancy group "+r.group+": "+a.a.hostname+" needs any one member"));
      edges.append(line);
    }
    for(const {x,y,a} of points.values()){
      const state=failed.has(a.asset_id)?"failed":affected.has(a.asset_id)?"affected":reduced.has(a.asset_id)?"reduced":"";
      const cls=["node",a.criticality>=4?"crit":"",state,active&&!state?"dim":"",a.asset_id===selectedId?"selected":""].filter(Boolean).join(" ");
      const label=state==="reduced"?"reduced redundancy":state;
      const meta=a.type+", C"+a.criticality+(label?", "+label:"");
      const g=svg("g",{tabindex:0,role:"button",class:cls});
      g.append(svg("title",{},a.hostname+": "+a.type+", criticality "+a.criticality+" of 5"+(label?", "+label:"")),svg("rect",{x:x-92,y:y-22,width:184,height:44,rx:3}),svg("text",{x,y:y-3,"text-anchor":"middle",class:"name"},a.hostname.slice(0,24)),svg("text",{x,y:y+13,"text-anchor":"middle",class:"meta"},meta));
      const choose=()=>{selectedId=a.asset_id;for(const n of view.querySelectorAll(".node.selected"))n.classList.remove("selected");g.classList.add("selected");onSelect(a)};
      g.addEventListener("click",choose);
      g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();choose()}});
      view.append(g);
    }
    root.append(view);
  }
  return {render};
})();
