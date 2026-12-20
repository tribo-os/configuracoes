const api='/api/loja/apps/associacoes'
const labels={
 pt:'Aplicativos|Tipos MIME|Ícones|Navegador|Áudio|Vídeo|Imagens|Documentos|Modelos 3D|Automático|Nenhum aplicativo compatível instalado|Buscar extensão ou tipo MIME|Padrão|Preferência salva|Não foi possível salvar|Escolher ícone|Nenhum resultado|As escolhas por formato têm prioridade sobre a categoria.',
 en:'Applications|MIME types|Icons|Browser|Audio|Video|Images|Documents|3D models|Automatic|No compatible app installed|Search extension or MIME type|Default|Preference saved|Could not save|Choose icon|No results|Format choices take priority over categories.',
 es:'Aplicaciones|Tipos MIME|Iconos|Navegador|Audio|Vídeo|Imágenes|Documentos|Modelos 3D|Automático|No hay aplicaciones compatibles instaladas|Buscar extensión o tipo MIME|Predeterminado|Preferencia guardada|No se pudo guardar|Elegir icono|Sin resultados|Las preferencias por formato tienen prioridad sobre la categoría.'
}
async function load(change){
 const response=await fetch(api,change?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(change)}:{cache:'no-store'})
 if(!response.ok)throw Error('HTTP '+response.status)
 return response.json()
}
export async function mount(root,{locale,title,esc}){
 const t=(labels[locale]||labels.pt).split('|')
 let model=await load(), tab=0, expanded='', busy=false
 root.className='mime-settings'
 root.innerHTML='<h1>'+esc(title)+'</h1><nav></nav><input type="search" class="paje-input"><small role="status"></small><div class="panel"></div>'
 const [nav,search,status,list]=root.querySelectorAll('nav,input,small,.panel')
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
   return '<div class="mime-row"><div>'+image(v.icon)+'<span><strong>'+esc(v.extensions.map(x=>'.'+x).join(' · '))+'</strong><small>'+esc(key)+'</small></span></div>'+(tab===1?select(key,key):button)+'</div>'+icons
  }).join('')+(!rows.length?t[16]:'')
 }
 async function save(kind,key,value){
  if(busy)return
  busy=true;list.inert=true;status.textContent='…'
  try{
   model=await load({kind,key,value})
   expanded='';status.textContent=t[13]
   parent.postMessage({type:'tribo:associations-changed'},location.origin)
  }catch(error){status.textContent=t[14]+' · '+error.message}
  finally{busy=false;list.inert=false;render()}
 }
 root.onclick=e=>{
  const d=e.target.closest('button')?.dataset
  if(!d||busy)return
  if('tab' in d){tab=Number(d.tab);expanded='';status.textContent=''}
  if('expand' in d)expanded=expanded===d.expand?'':d.expand
  if('icon' in d)return save('icons',expanded,d.icon)
  render()
 }
 list.onchange=e=>save('defaults',e.target.dataset.key,e.target.value)
 search.oninput=render
 render()
}
