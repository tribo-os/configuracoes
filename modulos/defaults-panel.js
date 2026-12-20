const api='/api/loja/apps/associacoes'
const labels={
 pt:'Aplicativos|Tipos MIME|Ícones|Navegador|Áudio|Vídeo|Imagens|Documentos|Modelos 3D|Automático|Nenhum aplicativo compatível instalado|Buscar extensão ou tipo MIME|Padrão|Preferência salva|Não foi possível salvar|Escolher ícone|Nenhum resultado|As escolhas por formato têm prioridade sobre a categoria.',
 en:'Applications|MIME types|Icons|Browser|Audio|Video|Images|Documents|3D models|Automatic|No compatible app installed|Search extension or MIME type|Default|Preference saved|Could not save|Choose icon|No results|Format choices take priority over categories.',
 es:'Aplicaciones|Tipos MIME|Iconos|Navegador|Audio|Vídeo|Imágenes|Documentos|Modelos 3D|Automático|No hay aplicaciones compatibles instaladas|Buscar extensión o tipo MIME|Predeterminado|Preferencia guardada|No se pudo guardar|Elegir icono|Sin resultados|Las preferencias por formato tienen prioridad sobre la categoría.'
}
const registryLabels={
 pt:['Adicionar tipo MIME','Tipo MIME','Extensões','Ex.: .abc, .xyz','Adicionar','Cancelar','Remover tipo MIME','Remover','O tipo e sua associação serão removidos.'],
 en:['Add MIME type','MIME type','Extensions','E.g. .abc, .xyz','Add','Cancel','Remove MIME type','Remove','The type and its association will be removed.'],
 es:['Añadir tipo MIME','Tipo MIME','Extensiones','Ej.: .abc, .xyz','Añadir','Cancelar','Eliminar tipo MIME','Eliminar','El tipo y su asociación se eliminarán.']
}
async function load(change){
 const response=await fetch(api,change?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(change)}:{cache:'no-store'})
 const data=await response.json().catch(()=>null)
 if(!response.ok||!data)throw Error(typeof data?.detail==='string'?data.detail:'HTTP '+response.status)
 return data
}
export async function mount(root,{locale,title,esc}){
 const t=(labels[locale]||labels.pt).split('|')
 const [addType,mimeLabel,extensionsLabel,example,add,cancel,removeType,remove,removeMessage]=registryLabels[locale]||registryLabels.pt
 let model=await load(), tab=0, expanded='', busy=false
 root.className='mime-settings'
 root.innerHTML='<h1>'+esc(title)+'</h1><nav></nav><div class="mime-tools"><input type="search" class="paje-input">'+
  '<button type="button" class="paje-btn" data-add>'+esc(addType)+'</button></div>'+
  '<small role="status"></small><div class="panel"></div><dialog class="mime-dialog" aria-labelledby="mime-edit-title"></dialog>'
 const [nav,search,status,list,dialog]=root.querySelectorAll('nav,input,small,.panel,dialog')
 const addButton=root.querySelector('[data-add]')
 search.placeholder=t[11];search.setAttribute('aria-label',t[11])
 const image=name=>'<img width="32" height="32" alt="" src="/app/paje/icons/system/mimetypes/'+esc(name)+'.svg">'
 function select(key,label){
  const ids=model.choices[key], chosen=model.defaults[key]
  const name=id=>esc(model.apps.find(a=>a.id===id)?.name||'')
  const inherited=model.defaults[model.types[key]?.group]
  const effective=model.types[key]?.handler||(ids.includes(inherited)?inherited:ids[0])
  const auto=!ids.length?t[10]:t[9]+(model.types[key]||ids.length===1?' · '+name(effective):'')
  return '<select class="paje-input" aria-label="'+esc(label)+'" data-key="'+esc(key)+'" '+(!ids.length?'disabled':'')+'><option value="">'+esc(auto)+'</option>'+ids.map(id=>'<option value="'+esc(id)+'" '+(chosen===id?'selected':'')+'>'+name(id)+'</option>').join('')+'</select>'
 }
 function render(){
  search.hidden=!tab
  addButton.hidden=tab!==1
  nav.innerHTML=t.slice(0,3).map((s,i)=>'<button class="paje-btn" data-tab="'+i+'" aria-pressed="'+(tab===i)+'">'+s+'</button>').join('')
  if(!tab){
   list.innerHTML=['browser','audio','video','image','document','model'].map((key,i)=>'<div class="mime-row"><strong>'+t[i+3]+'</strong>'+select(key,t[i+3])+'</div>').join('')
   return
  }
  const query=search.value.toLowerCase().trim().replace(/^\./,'')
  const rows=Object.entries(model.types).filter(([k,v])=>(k+' '+v.extensions.join(' ')).includes(query))
  list.innerHTML=(tab===1?'<p>'+t[17]+'</p>':'')+rows.map(([key,v])=>{
   const button='<button class="paje-btn" data-expand="'+esc(key)+'" aria-expanded="'+(expanded===key)+'">'+t[15]+'</button>'
   const icons=expanded===key?'<div class="mime-icons"><button data-icon="">'+t[12]+'</button>'+model.icons.map(icon=>'<button aria-label="'+esc(icon)+'" title="'+esc(icon)+'" data-icon="'+esc(icon)+'" aria-pressed="'+(v.icon===icon)+'">'+image(icon)+'</button>').join('')+'</div>':''
   const controls='<div class="mime-actions">'+select(key,key)+(v.custom?'<button type="button" class="paje-btn" data-remove="'+esc(key)+'">'+esc(remove)+'</button>':'')+'</div>'
   return '<div class="mime-row"><div>'+image(v.icon)+'<span><strong>'+esc(v.extensions.map(x=>'.'+x).join(' · '))+'</strong><small>'+esc(key)+'</small></span></div>'+(tab===1?controls:button)+'</div>'+icons
  }).join('')+(!rows.length?t[16]:'')
 }
 async function save(kind,key,value,extensions){

  if(busy)return
  busy=true;list.inert=true;status.textContent='…'
  try{
   model=await load({kind,key,value,extensions})
   expanded='';status.textContent=t[13]
   parent.postMessage({type:'tribo:associations-changed'},location.origin)
   return true
  }catch(error){
   status.textContent=t[14]+' · '+error.message
   const dialogError=dialog.querySelector('[role="alert"]')
   if(dialog.open&&dialogError)dialogError.textContent=error.message
   return false
  }
  finally{busy=false;list.inert=false;render()}
 }
 function editType(mime=''){
  const removing=Boolean(mime)
  dialog.innerHTML='<form><h2 id="mime-edit-title">'+esc(removing?removeType:addType)+'</h2>'+
   (removing?'<p><strong>'+esc(mime)+'</strong></p><p>'+esc(removeMessage)+'</p>':
    '<label>'+esc(mimeLabel)+'<input class="paje-input" name="mime" required maxlength="129" placeholder="application/x-exemplo"></label>'+
    '<label>'+esc(extensionsLabel)+'<input class="paje-input" name="extensions" required maxlength="300" placeholder="'+esc(example)+'"></label>')+
   '<p role="alert"></p><div class="mime-actions"><button type="button" class="paje-btn" data-cancel>'+esc(cancel)+'</button>'+
   '<button class="paje-btn paje-btn-primary" type="submit">'+esc(removing?remove:add)+'</button></div></form>'
  const form=dialog.querySelector('form')
  form.querySelector('[data-cancel]').onclick=()=>dialog.close()
  form.onsubmit=async event=>{
   event.preventDefault()
   const submit=form.querySelector('button[type="submit"]')
   submit.disabled=true
   const extensions=removing?undefined:form.elements.extensions.value.split(/[\s,]+/).filter(Boolean)
   if(await save('type',mime||form.elements.mime.value,removing?'remove':'add',extensions))dialog.close()
   submit.disabled=false
  }
  dialog.showModal()
 }
 root.onclick=e=>{
  const d=e.target.closest('button')?.dataset
  if(!d||busy)return
  if('add' in d)return editType()
  if('remove' in d)return editType(d.remove)
  if('tab' in d){tab=Number(d.tab);expanded='';status.textContent=''}
  if('expand' in d)expanded=expanded===d.expand?'':d.expand
  if('icon' in d)return save('icons',expanded,d.icon)
  render()
 }
 list.onchange=e=>save('defaults',e.target.dataset.key,e.target.value)
 search.oninput=render
 render()
}
