"use strict";
/* Layered topology. Rows are architecture layers (or zones); within a row, assets are ordered to sit
   near what they run on and depend on. Line style shows the relationship kind; color only shows the
   state of a simulated outage. */
const CyberGraph=(()=>{
  const ns="http://www.w3.org/2000/svg",LIMIT=150,ROW_H=112,TOP=8,NODE_H=42;
  const VERB={depends_on:"depends on",runs_on:"runs on",attached_to:"is attached to",connects_to:"talks to",hosts:"hosts"};
  const MARKER={depends_on:"cfArrow",attached_to:"cfTap"};
  let selectedId="";
  function svg(tag,attrs={},text){const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;return el}
  function catalog(){return typeof assetCatalog!=="undefined"&&assetCatalog?assetCatalog:{layers:[],types:[]}}
  function typeInfo(type){return catalog().types.find(t=>t.type===type)||{label:type,layer:"other"}}
  function clip(text,chars){text=String(text);return text.length>chars?text.slice(0,chars-1)+"…":text}
  function heights(assets,relationships){
    const prereq=new Map(assets.map(a=>[a.asset_id,[]]));
    for(const r of relationships)if(r.relation_type!=="connects_to"&&r.relation_type!=="hosts"&&prereq.has(r.source_id)&&prereq.has(r.target_id))prereq.get(r.source_id).push(r.target_id);
    const memo=new Map(),active=new Set();
    function h(id){if(memo.has(id))return memo.get(id);if(active.has(id))return 0;active.add(id);let v=0;for(const t of prereq.get(id)||[])v=Math.max(v,1+h(t));active.delete(id);memo.set(id,v);return v}
    for(const a of assets)h(a.asset_id);
    return memo;
  }
  function render(root,project,zone,search,onSelect,impact,opt={}){
    root.replaceChildren();
    const term=(search||"").trim().toLowerCase();
    const all=project.assets.filter(a=>(!zone||zone==="All zones"||a.zone===zone)&&(!term||[a.hostname,a.asset_id,a.ip_address||""].some(x=>String(x).toLowerCase().includes(term))));
    const assets=all.slice(0,LIMIT);
    if(!assets.length){const p=document.createElement("p");p.textContent=project.assets.length?"No assets match this filter.":"Add assets to see the topology.";root.append(p);return}
    if(all.length>LIMIT){const p=document.createElement("p");p.textContent="Showing "+LIMIT+" of "+all.length+" matching assets. Filter by zone or name to see the rest.";root.append(p)}
    const ids=new Set(assets.map(a=>a.asset_id)),byId=new Map(assets.map(a=>[a.asset_id,a]));
    const rels=project.relationships.filter(r=>ids.has(r.source_id)&&ids.has(r.target_id)&&r.source_id!==r.target_id);
    const failed=new Set(impact?.failed||[]),affected=new Set(impact?.affected||[]),reduced=new Set((impact?.redundancy?.reduced||[]).map(x=>x.asset_id)),active=failed.size>0;
    const focus=!active&&opt.focus&&ids.has(opt.focus)?opt.focus:"";
    const related=new Set(focus?[focus]:[]);
    if(focus)for(const r of rels){if(r.source_id===focus)related.add(r.target_id);if(r.target_id===focus)related.add(r.source_id)}

    // Rows: architecture layers top to bottom, or zones ordered so dependents sit above prerequisites.
    let keyOf,keys,labelOf;
    if(opt.group==="zone"){
      const h=heights(assets,rels);keyOf=a=>a.zone;labelOf=k=>k;
      const mean=k=>{const xs=assets.filter(a=>a.zone===k);return xs.reduce((s,a)=>s+(h.get(a.asset_id)||0),0)/xs.length};
      keys=[...new Set(assets.map(a=>a.zone))].sort((x,y)=>mean(y)-mean(x)||x.localeCompare(y));
    }else{
      const layers=catalog().layers;keyOf=a=>typeInfo(a.type).layer;labelOf=k=>layers.find(l=>l.id===k)?.label||k;
      const order=layers.map(l=>l.id);keys=[...new Set(assets.map(keyOf))].sort((x,y)=>(order.indexOf(x)+1||99)-(order.indexOf(y)+1||99));
    }
    const rows=keys.map(k=>assets.filter(a=>keyOf(a)===k).sort((a,b)=>String(a.type).localeCompare(String(b.type))||a.hostname.localeCompare(b.hostname)));
    const rowOf=new Map();rows.forEach((row,i)=>row.forEach(a=>rowOf.set(a.asset_id,i)));
    const neighbours=new Map(assets.map(a=>[a.asset_id,[]]));
    for(const r of rels){neighbours.get(r.source_id).push(r.target_id);neighbours.get(r.target_id).push(r.source_id)}
    const maxLen=Math.max(...rows.map(r=>r.length));
    const pos=new Map();
    const place=()=>rows.forEach(row=>{const off=(maxLen-row.length)/2;row.forEach((a,i)=>pos.set(a.asset_id,off+i))});
    place();
    // Barycenter sweeps: order each row by the mean position of its neighbours in other rows.
    for(let sweep=0;sweep<6;sweep++){
      const order=sweep%2?rows.map((_,i)=>i).reverse():rows.map((_,i)=>i);
      for(const ri of order){
        const row=rows[ri],key=new Map();
        for(const a of row){const ns2=neighbours.get(a.asset_id).filter(n=>rowOf.get(n)!==ri);key.set(a.asset_id,ns2.length?ns2.reduce((s,n)=>s+pos.get(n),0)/ns2.length:pos.get(a.asset_id))}
        row.sort((a,b)=>key.get(a.asset_id)-key.get(b.asset_id));
        const off=(maxLen-row.length)/2;row.forEach((a,i)=>pos.set(a.asset_id,off+i));
      }
    }

    const available=Math.max(640,(root.clientWidth||1100)-4);
    const step=Math.max(118,Math.min(196,Math.floor((available-16)/maxLen))),nodeW=step-14,chars=Math.max(10,Math.floor((nodeW-12)/6.6));
    const width=Math.max(available,maxLen*step+16),height=TOP+rows.length*ROW_H+8;
    const left=(width-maxLen*step)/2+8;
    const at=id=>({x:left+pos.get(id)*step+nodeW/2,y:TOP+rowOf.get(id)*ROW_H+ROW_H/2+8});
    const view=svg("svg",{viewBox:"0 0 "+width+" "+height,width,height,role:"group","aria-label":"Topology, "+assets.length+" assets in "+rows.length+" rows"+(active?", outage simulation shown":"")});
    const defs=svg("defs");
    // userSpaceOnUse keeps markers the same size whatever the line weight.
    const mid=k=>(root.id||"map")+"-"+k;
    for(const [id,cls] of [["cfArrow","arrow"],["cfArrowHot","arrow-hot"]]){const m=svg("marker",{id:mid(id),markerUnits:"userSpaceOnUse",markerWidth:10,markerHeight:10,refX:9,refY:5,orient:"auto"});m.append(svg("path",{d:"M0 0 L10 5 L0 10 Z",class:cls}));defs.append(m)}
    for(const [id,cls] of [["cfTap","arrow"],["cfTapHot","arrow-hot"]]){const m=svg("marker",{id:mid(id),markerUnits:"userSpaceOnUse",markerWidth:9,markerHeight:9,refX:4.5,refY:4.5});m.append(svg("circle",{cx:4.5,cy:4.5,r:3.5,class:cls}));defs.append(m)}
    view.append(defs);
    rows.forEach((row,i)=>{
      const y=TOP+i*ROW_H;
      view.append(svg("rect",{x:0,y,width,height:ROW_H-4,class:"band"+(i%2?" alt":"")}),svg("text",{x:10,y:y+18,class:"band-label"},labelOf(keys[i])+" ("+row.length+")"));
    });
    const edges=svg("g");view.append(edges);
    for(const r of rels){
      const a=at(r.source_id),b=at(r.target_id),kind=r.relation_type;
      const hot=active&&kind!=="connects_to"&&kind!=="hosts"&&affected.has(r.source_id)&&affected.has(r.target_id);
      let d;
      if(Math.abs(a.y-b.y)<1){const y=a.y-NODE_H/2;d="M"+a.x+" "+y+" C"+a.x+" "+(y-34)+" "+b.x+" "+(y-34)+" "+b.x+" "+(y-3)}
      else{const dir=Math.sign(b.y-a.y),y1=a.y+dir*NODE_H/2,y2=b.y-dir*(NODE_H/2+3),mid=(y1+y2)/2;d="M"+a.x+" "+y1+" C"+a.x+" "+mid+" "+b.x+" "+mid+" "+b.x+" "+y2}
      const cls="edge rel-"+kind+(r.group?" grp":"")+(hot?" hot":"")+(focus&&r.source_id!==focus&&r.target_id!==focus?" faint":"");
      const attrs={d,class:cls};if(MARKER[kind])attrs["marker-end"]="url(#"+mid(MARKER[kind]+(hot?"Hot":""))+")";
      const path=svg("path",attrs);
      path.append(svg("title",{},byId.get(r.source_id).hostname+" "+VERB[kind]+" "+byId.get(r.target_id).hostname+(r.group?" (redundancy group "+r.group+": any one is enough)":"")));
      edges.append(path);
    }
    for(const a of assets){
      const {x,y}=at(a.asset_id),info=typeInfo(a.type);
      const state=failed.has(a.asset_id)?"failed":affected.has(a.asset_id)?"affected":reduced.has(a.asset_id)?"reduced":"";
      const stateLabel=state==="reduced"?"reduced redundancy":state;
      const cls=["node",a.criticality>=4?"crit":"",state,(active&&!state)||(focus&&!related.has(a.asset_id))?"dim":"",a.asset_id===(opt.focus||selectedId)?"selected":"",a.type==="network_segment"?"segment":""].filter(Boolean).join(" ");
      const kindText=a.type==="network_segment"&&a.vlan?"VLAN "+a.vlan:info.label.split(" (")[0];
      const meta=stateLabel?stateLabel:kindText+", C"+a.criticality;
      const g=svg("g",{tabindex:0,role:"button",class:cls});
      const details=[info.label,"criticality "+a.criticality+" of 5",a.ip_address,a.software?(a.software+" "+(a.software_version||"")).trim():"",a.os?(a.os+" "+(a.os_version||"")).trim():"",stateLabel].filter(Boolean).join(", ");
      g.append(svg("title",{},a.hostname+": "+details),svg("rect",{x:x-nodeW/2,y:y-NODE_H/2,width:nodeW,height:NODE_H,rx:a.type==="network_segment"?NODE_H/2:3}),svg("text",{x,y:y-3,"text-anchor":"middle",class:"name"},clip(a.hostname,chars)),svg("text",{x,y:y+13,"text-anchor":"middle",class:"meta"},clip(meta,chars+4)));
      const choose=()=>{selectedId=a.asset_id;for(const n of view.querySelectorAll(".node.selected"))n.classList.remove("selected");g.classList.add("selected");onSelect(a)};
      g.addEventListener("click",choose);
      g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();choose()}});
      view.append(g);
    }
    root.append(view);
  }
  return {render};
})();
