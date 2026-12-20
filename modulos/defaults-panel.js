import {fileAssociations,saveFileAssociation} from '/app/paje/js/services/FileAssociations.js'

const labels={
 pt:'Aplicativos|Formatos de arquivo|Navegador|Áudio|Vídeo|Imagens|Documentos|Modelos 3D|Automático|Nenhum aplicativo compatível instalado|Buscar formato ou extensão|Ícone padrão|Preferência salva|Não foi possível salvar|Nenhum resultado',
 en:'Applications|File formats|Browser|Audio|Video|Images|Documents|3D models|Automatic|No compatible app installed|Search format or extension|Default icon|Preference saved|Could not save|No results',
 es:'Aplicaciones|Formatos de archivo|Navegador|Audio|Vídeo|Imágenes|Documentos|Modelos 3D|Automático|No hay aplicaciones compatibles instaladas|Buscar formato o extensión|Icono predeterminado|Preferencia guardada|No se pudo guardar|Sin resultados'
}
const registryLabels={
 pt:['Adicionar formato','Editar','Remover','Restaurar','Extensões','Ex.: .abc, .xyz','Opções avançadas','Tipo MIME (opcional)','Ícone','Salvar','Cancelar','Remover formato?','Este formato deixará de abrir por duplo clique.','Desativado','Atualize o Saci pela Loja para editar formatos.'],
 en:['Add format','Edit','Remove','Restore','Extensions','E.g. .abc, .xyz','Advanced options','MIME type (optional)','Icon','Save','Cancel','Remove format?','Double-click will stop opening files of this format.','Disabled','Update Saci from the Store to edit formats.'],
 es:['Añadir formato','Editar','Eliminar','Restaurar','Extensiones','Ej.: .abc, .xyz','Opciones avanzadas','Tipo MIME (opcional)','Icono','Guardar','Cancelar','¿Eliminar formato?','Este formato dejará de abrirse con doble clic.','Desactivado','Actualiza Saci desde la Tienda para editar formatos.']
}
export async function mount(root,{locale,title,esc}){
 const [appsTitle,formatsTitle,browser,audio,video,imageLabel,documents,models,automatic,noApp,searchLabel,defaultIcon,saved,failure,empty]=(labels[locale]||labels.pt).split('|')
 const [add,edit,remove,restore,extensionsLabel,example,advanced,mimeLabel,iconLabel,saveLabel,cancel,removeTitle,removeMessage,disabled,updateSaci]=registryLabels[locale]||registryLabels.pt
 let model=await fileAssociations(), tab=0, busy=false
 root.className='mime-settings'
 root.innerHTML='<h1>'+esc(title)+'</h1><nav></nav><div class="mime-tools"><input type="search" class="paje-input">'+
  '<button type="button" class="paje-btn" data-add>'+esc(add)+'</button></div>'+
  '<small role="status"></small><div class="panel"></div><dialog class="mime-dialog" aria-labelledby="mime-edit-title"></dialog>'
 const [nav,search,status,list,dialog]=root.querySelectorAll('nav,input,small,.panel,dialog')
 const addButton=root.querySelector('[data-add]')
 search.placeholder=searchLabel;search.setAttribute('aria-label',searchLabel)
 const icon=name=>'<img width="32" height="32" alt="" src="/app/paje/icons/system/mimetypes/'+esc(name||'mime-unknown')+'.svg">'
 const extensionList=extensions=>extensions.map(extension=>'.'+extension).join(', ')
 function select(key,label){
  const ids=model.choices[key]||[], chosen=model.defaults[key]
  const name=id=>model.apps.find(app=>app.id===id)?.name||''
  const effective=model.types[key]?.handler||ids[0]
  const auto=ids.length?[automatic,name(effective)].filter(Boolean).join(' · '):noApp
  return '<select class="paje-input" aria-label="'+esc(label)+'" data-key="'+esc(key)+'" '+(!ids.length?'disabled':'')+'><option value="">'+esc(auto)+'</option>'+ids.map(id=>'<option value="'+esc(id)+'" '+(chosen===id?'selected':'')+'>'+esc(name(id))+'</option>').join('')+'</select>'
 }
 function render(){
  search.hidden=!tab
  addButton.hidden=!tab||!model.managed
  nav.innerHTML=[appsTitle,formatsTitle].map((title,i)=>'<button class="paje-btn" data-tab="'+i+'" aria-pressed="'+(tab===i)+'">'+esc(title)+'</button>').join('')
  if(!tab){
   list.innerHTML=[['browser',browser],['audio',audio],['video',video],['image',imageLabel],['document',documents],['model',models]].map(([key,label])=>'<div class="mime-row"><strong>'+esc(label)+'</strong>'+select(key,label)+'</div>').join('')
   return
  }
  const query=search.value.toLowerCase().trim().replace(/^\./,'')
  const rows=Object.entries(model.types).filter(([key,item])=>(key+' '+[...item.extensions,...(item.baseExtensions||[])].join(' ')).includes(query))
  list.innerHTML=(!model.managed?'<p>'+esc(updateSaci)+'</p>':'')+rows.map(([key,item])=>{
   const active=item.extensions.length>0
   const name=extensionList(active?item.extensions:item.baseExtensions||[])
   const controls=model.managed&&item.baseExtensions?'<button type="button" class="paje-btn" data-edit="'+esc(key)+'">'+esc(edit)+'</button>'+
    '<button type="button" class="paje-btn" '+(active?'data-remove':'data-restore')+'="'+esc(key)+'">'+esc(active?remove:restore)+'</button>':''
   return '<div class="mime-row"><div>'+icon(item.icon)+'<span><strong>'+esc(name)+'</strong><small>'+esc(active?key:disabled)+'</small></span></div>'+
    '<div class="mime-actions">'+(active?select(key,name):'')+controls+'</div></div>'
  }).join('')+(!rows.length?esc(empty):'')
 }
 async function save(change){
  if(busy)return false
  busy=true;list.inert=true;status.textContent='…'
  try{
   model=await saveFileAssociation(change)
   status.textContent=saved
   parent.postMessage({type:'tribo:associations-changed'},location.origin)
   return true
  }catch(error){
   status.textContent=failure+' · '+error.message
   const dialogError=dialog.querySelector('[role="alert"]')
   if(dialog.open&&dialogError)dialogError.textContent=error.message
   return false
  }
  finally{busy=false;list.inert=false;render()}
 }
 function editType(action,key=''){
  const item=model.types[key], removing=action==='remove'
  let selected=model.overrides[key]||''
  dialog.innerHTML='<form><h2 id="mime-edit-title">'+esc(removing?removeTitle:item?edit:add)+'</h2>'+
   (removing?'<p><strong>'+esc(extensionList(item.extensions))+'</strong></p><p>'+esc(removeMessage)+'</p>':
    '<label>'+esc(extensionsLabel)+'<input class="paje-input" name="extensions" required maxlength="300" placeholder="'+esc(example)+'" value="'+esc(item?extensionList(item.extensions.length?item.extensions:item.baseExtensions):'')+'"></label>'+
    (!item?'<details><summary>'+esc(advanced)+'</summary><label>'+esc(mimeLabel)+'<input class="paje-input" name="mime" maxlength="129"></label></details>':'')+
    '<div class="mime-icons" role="group" aria-label="'+esc(iconLabel)+'"><button type="button" data-icon="">'+esc(defaultIcon)+'</button>'+
    model.icons.map(name=>'<button type="button" title="'+esc(name.slice(5))+'" aria-label="'+esc(name.slice(5))+'" data-icon="'+esc(name)+'">'+icon(name)+'</button>').join('')+'</div>')+
   '<small role="alert"></small><div class="mime-actions"><button type="button" class="paje-btn" data-cancel>'+esc(cancel)+'</button>'+
   '<button class="paje-btn paje-btn-primary" type="submit">'+esc(removing?remove:saveLabel)+'</button></div></form>'
  const form=dialog.querySelector('form')
  function showIcon(){
   for(const button of form.querySelectorAll('[data-icon]'))button.setAttribute('aria-pressed',String(selected===button.dataset.icon))
  }
  showIcon()
  form.onclick=event=>{
   const button=event.target.closest('[data-icon]')
   if(button){selected=button.dataset.icon;showIcon()}
  }
  form.querySelector('[data-cancel]').onclick=()=>dialog.close()
  form.onsubmit=async event=>{
   event.preventDefault()
   const submit=form.querySelector('button[type="submit"]')
   submit.disabled=true
   const extensions=removing?[]:form.elements.extensions.value.split(/[\s,]+/).filter(Boolean)
   if(await save({kind:'type',key:key||form.elements.mime.value,value:action,extensions,icon:removing?null:selected}))dialog.close()
   submit.disabled=false
  }
  dialog.showModal()
 }
 root.onclick=event=>{
  const d=event.target.closest('button')?.dataset
  if(!d||busy)return
  if('add' in d)return editType('add')
  if('edit' in d)return editType('edit',d.edit)
  if('remove' in d)return editType('remove',d.remove)
  if('restore' in d)return save({kind:'type',key:d.restore,value:'restore'})
  if('tab' in d){tab=Number(d.tab);status.textContent='';render()}
 }
 list.onchange=event=>save({kind:'defaults',key:event.target.dataset.key,value:event.target.value})
 search.oninput=render
 render()
}
