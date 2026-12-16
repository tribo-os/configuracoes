const labels={
 pt:['Interface','Código e terminal','Escala do texto','Suavizar texto','Ajuste à grade de pixels','Subpixels','Nenhum','Leve','Médio','Forte','Cinza · recomendado','Aplicar','Restaurar padrão','Loja de fontes','Pesquisar fontes','Instalar','Instalada','Licença','Digite para experimentar','Ajustes','Usar fonte','Alterações aplicadas.','Reabra o Firefox para aplicar as preferências nativas. No desktop, encerre e inicie a sessão.','Não foi possível salvar.','Instale uma fonte para usá-la offline nesta conta.','Use RGB ou BGR apenas se conhecer a ordem dos subpixels da tela.','Sem resultados','Fonte instalada. Clique em Usar fonte para selecioná-la.'],
 en:['Interface','Code and terminal','Text scale','Smooth text','Pixel grid hinting','Subpixels','None','Slight','Medium','Full','Grayscale · recommended','Apply','Restore defaults','Font store','Search fonts','Install','Installed','License','Type to preview','Settings','Use font','Changes applied.','Reopen Firefox for native preferences. Sign out and back in for the desktop.','Unable to save.','Install a font to use it offline in this account.','Use RGB or BGR only if you know the subpixel order of your display.','No results','Installed. Choose Use font to select it.'],
 es:['Interfaz','Código y terminal','Escala del texto','Suavizar texto','Ajuste a la cuadrícula','Subpíxeles','Ninguno','Leve','Medio','Fuerte','Grises · recomendado','Aplicar','Restaurar valores','Tienda de fuentes','Buscar fuentes','Instalar','Instalada','Licencia','Escribe para probar','Ajustes','Usar fuente','Cambios aplicados.','Abre Firefox de nuevo para las preferencias nativas. Reinicia la sesión del escritorio.','No se pudo guardar.','Instala una fuente para usarla sin conexión en esta cuenta.','Usa RGB o BGR solo si conoces el orden de los subpíxeles de la pantalla.','Sin resultados','Instalada. Pulsa Usar fuente para seleccionarla.']
}
const endpoint='/api/settings/controls/fonts'
async function request(profile){
  const response=await fetch(endpoint,profile?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(profile)}:{cache:'no-store'})
  if(!response.ok)throw Error('HTTP '+response.status)
  return response.json()
}

export async function mount(root,{locale,title,esc}){
  const t=labels[locale]||labels.pt
  const data=await request()
  const {catalog,defaults}=data
  let saved=data.profile
  root.classList.add('font-page')
  root.innerHTML=`<header class="section-heading"><h1>${esc(title)}</h1></header>
    <div class="type-tabs" role="tablist" aria-label="${esc(title)}">
      <button role="tab" id="type-settings" aria-controls="type-options">${t[19]}</button>
      <button role="tab" id="type-shop" aria-controls="type-store">${t[13]}</button>
    </div>
    <output role="status"></output>
    <form class="panel" id="type-options" role="tabpanel" aria-labelledby="type-settings">
      <div class="type-options">
        <label>${t[0]}<select class="paje-input" name="sans"></select></label>
        <label>${t[1]}<select class="paje-input" name="mono"></select></label>
      </div>
      <label class="setting-row">${t[2]}<input name="scale" type="range" min="85" max="130" step="1"><b></b></label>
      <label class="setting-row">${t[3]}<input name="antialias" type="checkbox" role="switch" class="toggle"></label>
      <div class="type-options">
        <label>${t[4]}<select class="paje-input" name="hint"></select></label>
        <label>${t[5]}<select class="paje-input" name="rgba"></select></label>
      </div>
      <small>${t[25]}</small>
      <div class="type-buttons"><button class="paje-btn" type="button" data-default>${t[12]}</button><button class="paje-btn paje-btn-primary">${t[11]}</button></div>
      <small>${t[22]}</small>
    </form>
    <section id="type-store" role="tabpanel" aria-labelledby="type-shop" hidden>
      <div class="type-options">
        <label>${t[14]}<input class="paje-input" type="search" placeholder="Inter, Lora…"></label>
        <label>${t[18]}<input class="paje-input" data-sample maxlength="100" placeholder="Aa Bb Çç 0123…"></label>
      </div>
      <small>Google Fonts · ${t[24]}</small>
      <div class="type-gallery"></div>
    </section>`
  const get=s=>root.querySelector(s)
  const form=get('form'), fields=form.elements, status=get('output')
  const search=get('[type=search]'), gallery=get('.type-gallery')
  const family=id=>JSON.stringify(catalog[id].name)
  function preview(){
    const scale=Number(fields.scale.value)
    get('b').textContent=scale+'%'
    fields.rgba.disabled=!fields.antialias.checked
    for(const role of ['sans','mono'])fields[role].style.fontFamily=family(fields[role].value)
  }
  const tabs=[...root.querySelectorAll('[role=tab]')]
  function activate(index){
    tabs.forEach((tab,i)=>{
      tab.setAttribute('aria-selected',String(i===index))
      tab.tabIndex=i===index?0:-1
      get('#'+tab.getAttribute('aria-controls')).hidden=i!==index
    })
    status.textContent=''
  }
  tabs.forEach((tab,index)=>{
    tab.onclick=()=>activate(index)
    tab.onkeydown=e=>{
      if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return
      e.preventDefault()
      const next=e.key==='Home'?0:e.key==='End'?1:1-index
      activate(next)
      tabs[next].focus()
    }
  })
  activate(0)
  const sample=get('[data-sample]')
  function updateSamples(){
    for(const line of gallery.querySelectorAll('.type-sample')){
      line.textContent=sample.value.trim()||line.dataset.example
    }
  }
  sample.oninput=updateSamples
  function populate(profile){
    for(const role of ['sans','mono']){
      const select=fields[role]
      select.replaceChildren()
      for(const id of saved.installed)if(catalog[id].role===role)select.add(new Option(catalog[id].name,id))
    }
    for(const key of ['sans','mono','scale','hint','rgba'])fields[key].value=profile[key]
    fields.antialias.checked=profile.antialias
    preview()
  }
  function values(){
    const profile={...saved}
    for(const key of ['sans','mono','hint','rgba'])profile[key]=fields[key].value
    profile.antialias=fields.antialias.checked
    profile.scale=Number(fields.scale.value)
    return profile
  }
  async function save(id){
    const draft=values()
    root.inert=true
    status.textContent='…'
    try{
      const update=id?{...saved,installed:[...saved.installed,id]}:draft
      saved=(await request(update)).profile
      populate(id?draft:saved)
      showGallery()
      status.textContent=id?catalog[id].name+' · '+t[27]:t[21]
      parent.postMessage({type:'tribo:fonts-saved'},location.origin)
    }catch(e){status.textContent=t[23]+' '+e.message}
    finally{root.inert=false}
  }
  function showGallery(){
    gallery.replaceChildren()
    for(const [id,item] of Object.entries(catalog)){
      if(!item.name.toLowerCase().includes(search.value.trim().toLowerCase()))continue
      const card=document.createElement('article')
      card.className='panel'
      const installed=saved.installed.includes(id)
      card.innerHTML=`<div class="type-name"><strong></strong>${installed?'<small>✓ '+t[16]+'</small>':''}</div>
        <div class="type-sample"></div><small>${t[item.role==='mono'?1:0]} · ${Math.ceil(item.size/1024)} KiB</small>
        <div class="type-buttons"><button class="paje-btn paje-btn-sm ${installed?'':'paje-btn-primary'}">${t[installed?20:15]}</button>
        <details><summary>${t[17]} · OFL</summary><pre></pre></details></div>`
      const name=card.querySelector('strong')
      name.textContent=item.name
      name.style.fontFamily=family(id)
      const line=card.querySelector('.type-sample')
      line.style.fontFamily=family(id)
      line.dataset.example=item.role==='mono'?'const tribo = 123;':'Aa Bb Çç Áé 0123'
      card.querySelector('button').onclick=()=>{
        if(!installed)return save(id)
        fields[item.role].value=id
        preview()
        activate(0)
        fields[item.role].focus()
      }
      const details=card.querySelector('details'),text=card.querySelector('pre')
      details.ontoggle=async()=>{
        if(!details.open||text.textContent)return
        try{
          const license=await fetch('/paje-ui/fonts/'+id+'/OFL.txt')
          if(!license.ok)throw Error('HTTP '+license.status)
          text.textContent=await license.text()
        }catch(e){text.textContent=e.message}
      }
      gallery.append(card)
    }
    updateSamples()
    if(!gallery.children.length)gallery.textContent=t[26]
  }
  for(const [i,key] of ['none','slight','medium','full'].entries())fields.hint.add(new Option(t[i+6],key))
  for(const key of ['none','rgb','bgr'])fields.rgba.add(new Option(key==='none'?t[10]:key.toUpperCase(),key))
  form.oninput=preview
  form.onsubmit=e=>{e.preventDefault();save()}
  get('[data-default]').onclick=()=>populate(defaults)
  search.oninput=showGallery
  populate(saved)
  showGallery()
}
