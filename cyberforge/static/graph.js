"use strict";
const CyberGraph=(()=>{
 const ns="http://www.w3.org/2000/svg";
 function svg(tag,attrs={},text){let el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;return el}
 function render(root,project,zone,search,onSelect){
   root.replaceChildren();let term=search.trim().toLowerCase(),all=project.assets.filter(a=>(zone==="All zones"||a.zone===zone)&&(!term||[a.hostname,a.asset_id].some(x=>x.toLowerCase().includes(term))));
   let assets=all.slice(0,150);if(!assets.length){root.textContent="No matching assets";return}
   if(all.length>150){let p=document.createElement("p");p.textContent="Showing 150 of "+all.length+" matching nodes; narrow your filter.";root.append(p)}
   let groups=new Map();for(let a of assets){if(!groups.has(a.zone))groups.set(a.zone,[]);groups.get(a.zone).push(a)}
   let width=Math.max(700,groups.size*220),height=Math.max(250,Math.max(...Array.from(groups.values(),g=>g.length))*70+75),view=svg("svg",{viewBox:"0 0 "+width+" "+height,width,height,role:"group","aria-label":"Infrastructure dependency graph"});
   let defs=svg("defs"),marker=svg("marker",{id:"cfArrow",markerWidth:8,markerHeight:8,refX:7,refY:4,orient:"auto"});marker.append(svg("path",{d:"M0 0 L8 4 L0 8 Z",fill:"#94a3b8"}));defs.append(marker);view.append(defs);
   let points=new Map(),index=0;
   for(let [name,items] of groups){let x=20+index++*220;view.append(svg("rect",{x,y:12,width:205,height:height-24,rx:9,fill:"#162337",stroke:"#40536c"}));view.append(svg("text",{x:x+12,y:35,fill:"#7dd3fc","font-size":13},name.slice(0,24)));items.forEach((a,i)=>points.set(a.asset_id,{x:x+102,y:70+i*70,a}))}
   for(let r of project.relationships){let a=points.get(r.source_id),b=points.get(r.target_id);if(!a||!b)continue;let dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy)||1;view.append(svg("line",{x1:a.x+dx/len*25,y1:a.y+dy/len*25,x2:b.x-dx/len*28,y2:b.y-dy/len*28,stroke:"#94a3b8","stroke-width":1.5,"stroke-dasharray":r.relation_type==="depends_on"?"none":"5 5","marker-end":"url(#cfArrow)"}))}
   for(let {x,y,a} of points.values()){let g=svg("g",{tabindex:0,role:"button","aria-label":a.hostname+" "+a.type});g.append(svg("rect",{x:x-86,y:y-21,width:172,height:42,rx:8,fill:"#243a52",stroke:a.criticality>=4?"#f59e0b":"#64748b"}),svg("text",{x,y:y-3,fill:"#f1f5f9","font-size":12,"text-anchor":"middle"},a.hostname.slice(0,22)),svg("text",{x,y:y+12,fill:"#a7b8cc","font-size":10,"text-anchor":"middle"},a.type+" · C"+a.criticality));g.addEventListener("click",()=>onSelect(a));g.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();onSelect(a)}});view.append(g)}
   root.append(view);
 }
 return {render};
})();
