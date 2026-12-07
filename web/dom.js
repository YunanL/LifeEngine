/* Preserve live canvases and focused controls when telemetry changes. */
function patchHTML(root,html){
  const template=document.createElement('template');template.innerHTML=html;
  const key=node=>node.nodeType===1?(node.id||['pet','eyeMode','eyeSample','param'].map(k=>node.dataset[k]===undefined?'':k+':'+node.dataset[k]).filter(Boolean).join('|')):'';
  function patch(parent,wanted){
    const old=[...parent.childNodes],used=new Set();let cursor=parent.firstChild;
    for(const incoming of [...wanted.childNodes]){
      const identity=key(incoming);
      let current=identity?old.find(n=>!used.has(n)&&key(n)===identity&&n.nodeName===incoming.nodeName):
        old.find(n=>!used.has(n)&&!key(n)&&n.nodeType===incoming.nodeType&&n.nodeName===incoming.nodeName);
      if(!current){current=incoming.cloneNode(true);parent.insertBefore(current,cursor);}
      else{
        used.add(current);
        if(current!==cursor)parent.insertBefore(current,cursor);
        if(current.nodeType===3){if(current.data!==incoming.data)current.data=incoming.data;}
        else if(current.nodeType===1){
          const canvas=current.tagName==='CANVAS';
          for(const a of [...current.attributes])if(!incoming.hasAttribute(a.name)&&!(canvas&&['width','height','data-expression'].includes(a.name)))current.removeAttribute(a.name);
          for(const a of [...incoming.attributes])if(current.getAttribute(a.name)!==a.value)current.setAttribute(a.name,a.value);
          if(current!==document.activeElement&&current.tagName==='INPUT'){
            if(incoming.hasAttribute('value'))current.value=incoming.value;
            if(current.type==='checkbox')current.checked=incoming.checked;
          }
          if(!canvas)patch(current,incoming);
        }
      }
      cursor=current.nextSibling;
    }
    for(const node of old)if(!used.has(node)&&node.parentNode===parent)parent.removeChild(node);
  }
  patch(root,template.content);
}
