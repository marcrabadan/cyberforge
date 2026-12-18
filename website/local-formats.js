'use strict';

// Recognize a bounded, data-only subset. Reject unsupported structures instead of guessing links.
const localFormats = (() => {
  function yaml(text) {
    if (text.includes('\t') || text.includes('\0')) throw Error();
    const documents = text.replace(/^\uFEFF/,'').split(/^---[ ]*(?:#.*)?\r?$/m).filter(x=>x.trim());
    if (documents.length>50) throw Error();
    const parse = doc => {
      const rows = doc.split(/\r?\n/).filter(x=>x.trim()&&!x.trim().startsWith('#')).map(line=>({
        indent:line.length-line.trimStart().length, value:line.trim().replace(/ +#.*$/,'')
      }));
      let index=0;
      function scalar(value) {
        if(value==='{}')return Object.create(null);
        if(/^\[[\w., -]*\]$/.test(value))return value.slice(1,-1).split(',').map(x=>x.trim()).filter(Boolean);
        if(/^"[^"\\]*"$|^'[^']*'$/.test(value))return value.slice(1,-1);
        if(!/^[a-zA-Z0-9._:/@+-][a-zA-Z0-9._:/@+ -]*$/.test(value))throw Error();
        return value;
      }
      function parseBlock(indent,depth) {
        if(depth>24)throw Error();
        const array=rows[index].value.startsWith('- ');
        const out=array?[]:Object.create(null);
        while(index<rows.length && rows[index].indent===indent){
          const value=rows[index++].value;
          if(array){
            if(!value.startsWith('- '))throw Error();
            if(/^[-] [\w.-]+:( |$)/.test(value)){
              rows[--index]={indent:indent+2,value:value.slice(2)};
              out.push(parseBlock(indent+2,depth+1));
            }else out.push(scalar(value.slice(2)));
          }else{
            const pair=value.match(/^([a-zA-Z0-9_.-]+):(?: +(.+))?$/);
            if(!pair || Object.hasOwn(out,pair[1]))throw Error();
            const nested=rows[index]?.indent>indent;
            if(pair[2]&&nested)throw Error();
            out[pair[1]]=nested?parseBlock(rows[index].indent,depth+1):pair[2]?scalar(pair[2]):Object.create(null);
          }
        }
        return out;
      }
      if(!rows.length||rows.length>3000||rows[0].indent)throw Error();
      const out=parseBlock(0,0);
      if(index!==rows.length)throw Error();
      return out;
    };
    const items=documents.map(parse);
    if(items.length===1)return items[0];
    if(!items.length||items.some(x=>!x.kind))throw Error();
    return {kind:'List',items};
  }

  function diagram(text) {
    const rows=text.trim().split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    if(!/^(?:graph|flowchart) (?:LR|TB|TD|BT|RL)$/.test(rows.shift()))throw Error();
    const nodes=new Set(),relationships=[];
    for(const line of rows){
      const edge=line.match(/^([\w.-]+)\s+-->\s+([\w.-]+);?$/);
      if(!edge)throw Error();
      nodes.add(edge[1]);nodes.add(edge[2]);
      relationships.push({source_id:edge[1],target_id:edge[2],relation_type:'depends_on'});
    }
    return {assets:[...nodes].map(asset_id=>({asset_id})),relationships};
  }

  // EVTX 3.x record headers only. Never interpret BinXML, templates or message payloads.
  function evtx(buffer) {
    const input=new DataView(buffer);
    const word=i=>input.getUint32(i,true);
    const signature=(i,value)=>Array.from(value).every((c,j)=>input.getUint8(i+j)===c.charCodeAt(0));
    const count=input.getUint16(42,true);
    if(!signature(0,'ElfFile\0')||word(32)!==128||input.getUint16(38,true)!==3||
       input.getUint16(40,true)!==4096||!count||buffer.byteLength!==4096+count*65536)throw Error();
    const rows=[];
    for(let start=4096;start<buffer.byteLength;start+=65536){
      if(!signature(start,'ElfChnk\0')||word(start+40)!==128)throw Error();
      const last=word(start+44),end=word(start+48);
      if(end>65536||end<512||last>=end)throw Error();
      if(last===0&&end===512)continue;
      let pos=512;
      while(true){
        const offset=start+pos, size=word(offset+4);
        if(pos>last||word(offset)!==0x2a2a||size<32||pos+size>end||word(offset+size-4)!==size)throw Error();
        const record=input.getBigUint64(offset+8,true);
        const millis=Number(input.getBigUint64(offset+16,true)/10000n)-11644473600000;
        rows.push({timestamp:new Date(millis).toISOString(),source:'EVTX',
          message:'Record '+record+' · header only · event type and payload unknown'});
        if(rows.length>5000)throw Error();
        if(pos===last)break;
        pos+=size;
      }
    }
    if(!rows.length)throw Error();
    return rows;
  }
  return {yaml,diagram,evtx};
})();
if(typeof module!=='undefined')module.exports=localFormats;
