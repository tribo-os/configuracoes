import * as appearance from '/paje-ui/js/core/Appearance.js'
import {gallery} from './pointer-gallery.js'
import {defaults,pointer,pointers,applyAppearance} from '/paje-ui/js/core/Appearance.js'
import {GOOGLE_FONTS_SANS,GOOGLE_FONTS_MONO,HARMONY_MODES,SEED_PRESETS,isHarmoniousAccent,generateDesignTokens} from '/paje-ui/js/design-compiler.js'
const endpoint='/api/settings/controls/appearance'
const labels={
 pt:'Cores|Ícones|Ponteiro|Escuro|Claro|Alto contraste|Destaque|Fundo|Superfície|Texto|Borda|Cantos|Espaçamento|Padrão|Retos|Suaves|Compacto|Amplo|Original|Monocromático|Vibrante|Tamanho|Sistema|Grafite|Neve|Lagoa|Âmbar|Aplicar|Restaurar padrão|Alterações aplicadas|Outras cores|Prévia|Título|Mova o mouse aqui|Restaurar esta aba|Erro ao salvar|Área de trabalho|Estilo|Teste o clique',
 en:'Colors|Icons|Pointer|Dark|Light|High contrast|Accent|Background|Surface|Text|Border|Corners|Spacing|Default|Square|Soft|Compact|Spacious|Original|Monochrome|Vivid|Size|System|Graphite|Snow|Lagoon|Amber|Apply|Restore defaults|Changes applied|More colors|Preview|Title|Move the mouse here|Reset tab|Save failed|Desktop|Style|Test click',
 es:'Colores|Iconos|Puntero|Oscuro|Claro|Alto contraste|Acento|Fondo|Superficie|Texto|Borde|Esquinas|Espaciado|Predeterminado|Rectos|Suaves|Compacto|Amplio|Original|Monocromático|Vibrante|Tamaño|Sistema|Grafito|Nieve|Laguna|Ámbar|Aplicar|Restaurar valores|Cambios aplicados|Más colores|Vista previa|Título|Mueve el ratón aquí|Restaurar pestaña|Error al guardar|Escritorio|Estilo|Probar clic'
}
const modes=['dark','light','high-contrast']
const iconSources=['files.svg','firefox.png','store.svg','terminal.svg']
const icons=()=>iconSources.map(file=>'<img alt="" src="/app/paje/icons/system/apps/'+file+'">').join('')
export async function mount(root,{title,locale,esc}){
 const t=(labels[locale]||labels.pt).split('|')
 const response=await fetch(endpoint,{cache:'no-store'})
 if(!response.ok)throw Error('HTTP '+response.status)
 let draft=await response.json()||defaults()
 draft.theme=document.documentElement.dataset.theme||draft.theme
 const source=await (await fetch('/paje-ui/css/tokens.css')).text()
 const tokens=selector=>Object.fromEntries([...source.split(selector+' {')[1].split('}')[0].matchAll(/(--paje-(?:color|volume|fs)-[\w-]+):\s*([^;]+)/g)].map(m=>[m[1],m[2]]))
 const base=mode=>({...tokens(':root'),...(mode==='dark'?{}:tokens('[data-theme="'+mode+'"]'))})
 const colors=mode=>({...base(mode),...draft.palettes[mode]})
 const customAvailable=!!appearance.pointerColors
 const custom=({pt:['Personalizado','Cor do ponteiro','Contorno automático','Use seis dígitos hexadecimais.'],en:['Custom','Pointer color','Automatic outline','Use six hexadecimal digits.'],es:['Personalizado','Color del puntero','Contorno automático','Usa seis dígitos hexadecimales.']})[locale]
 const hex=/^#[0-9a-f]{6}$/i
 const customColor=()=>draft.cursorColor||'#a477ff'
 function customControls(){
   const color=customColor()
   return `<div class="cursor-color">
    <label>${custom[1]} <input type="color" value="${color}" data-tint></label>
    <input class="paje-input" type="text" value="${color}" maxlength="7" aria-label="HEX" data-hex spellcheck="false">
    <small>${custom[2]}</small>
   </div>`
 }
 let dsState={seed:'#E67E22',harmony:'tonal_spot',radius:10,fontSans:'Inter',fontMono:'JetBrains Mono',accentOverride:''}
 try{const r=await fetch('/api/design-system/config');if(r.ok){const d=await r.json();Object.assign(dsState,d.config||{})}}catch{}
 let tab=0
 root.className='appearance-page'
 root.innerHTML=`<header class="section-heading"><h1>${esc(title)}</h1></header>
 <div class="type-tabs" role="tablist">${[0,1,2].map(i=>`<button role="tab" data-tab="${i}">${t[i]}</button>`).join('')}<button role="tab" data-tab="3">Design System</button></div>
 <section role="tabpanel"></section><div class="type-buttons">
 <button class="paje-btn" data-tab-reset>${t[34]}</button><button class="paje-btn" data-reset>${t[28]}</button><output role="status"></output>
 <button class="paje-btn paje-btn-primary" data-apply>${t[27]}</button></div>`
 const find=s=>root.querySelector(s)
 const panel=find('section')
 const status=find('output')
 const buttons=(key,options)=>`<div class="appearance-choices">${options.map(([value,label,art=''])=>`<button data-field="${key}" data-value="${value}" aria-pressed="${draft[key]===value}">${art}<span>${label}</span></button>`).join('')}</div>`
 function colorPage(){
   const active=colors(draft.theme)
   const main=['primary','bg','surface','text','border'].map(k=>'--paje-color-'+k)
   function swatch(key,label){
     const raw=active[key]
     const value=raw.startsWith('var(')?active[raw.slice(4,-1)]:raw
     return `<label><input type="color" data-token="${key}" value="${value}">${label}</label>`
   }
   return buttons('theme',modes.map((mode,i)=>{
     const c=colors(mode)
     return [mode,t[i+3],`<div class="appearance-mini" style="background:${c['--paje-color-bg']};color:${c['--paje-color-text']}"><b style="background:${c['--paje-color-surface']};border-color:${c['--paje-color-primary']}">Aa</b></div>`]
   }))+`<div class="panel"><div class="appearance-swatches">${main.map((k,i)=>swatch(k,t[i+6])).join('')}</div>
   <details><summary>${t[30]}</summary><div class="appearance-swatches">${Object.keys(active).filter(k=>!main.includes(k)).map(k=>swatch(k,k.slice(7))).join('')}</div></details>
   <div class="type-options">${[[11,'radius',['native','square','soft'],[13,14,15]],[12,'spacing',['native','compact','roomy'],[13,16,17]]].map(([i,key,opts,names])=>`<label>${t[i]}<select class="paje-input" data-option="${key}">${opts.map((o,j)=>`<option value="${o}" ${draft[key]===o?'selected':''}>${t[names[j]]}</option>`).join('')}</select></label>`).join('')}</div></div>`
 }
 function render(){
   root.querySelectorAll('[data-tab]').forEach((button,i)=>button.setAttribute('aria-selected',String(tab===i)))
   let body
   if(tab===0)body=colorPage()
   if(tab===1)body=buttons('icons',['original','mono','vivid'].map((style,i)=>[style,t[18+i],'<div class="appearance-icons '+style+'">'+icons()+'</div>']))+
    '<h3>'+t[21]+' · '+t[36]+'</h3>'+buttons('iconSize',[40,48,56].map(n=>[n,n+' px']))
   if(tab===2){
     const choices=['system',...Object.keys(pointers)]
     if(customAvailable)choices.push('custom')
     body=buttons('cursor',choices.map((style,i)=>{
       const name=style==='custom'?custom[0]:t[22+i]
       const color=style==='custom'?customColor():style
       return [style,name,i?'<img width="36" height="36" src="'+pointer(color,36)+'" alt="">':'<span class="system-arrow">↖</span>']
     }))
     if(draft.cursor==='custom')body+=customControls()
     if(draft.cursor!=='system')body+='<h3>'+t[21]+'</h3>'+buttons('size',[24,32,40,48].map(n=>[n,n+' px']))
   }
   if(tab===2){panel.innerHTML=body;gallery(panel,draft,locale);return}
   if(tab===3){
     const compiled=generateDesignTokens(dsState)
     const pal=draft.theme==='light'?compiled.light:compiled.dark
     const minRatio=Math.min(compiled.wcag.darkPrimaryText,compiled.wcag.lightPrimaryText)
     panel.innerHTML=`<div class="panel" style="display:grid;gap:14px">
       <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px">
         <strong>Teoria das Cores &amp; Google Fonts (Compilador Global)</strong>
         <span class="tribo-badge ${minRatio>=4.5?'tribo-badge-success':'tribo-badge-warning'}">WCAG ${minRatio>=7?'AAA':'AA'} (${minRatio}:1)</span>
       </div>
       <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px">
         <label style="display:grid;gap:6px"><span>Cor Semente</span><div style="display:flex;gap:8px"><input type="color" data-ds="seed" value="${dsState.seed}"><div style="display:flex;flex-wrap:wrap;gap:5px">${SEED_PRESETS.map(p=>`<button type="button" data-ds-seed="${p.hex}" title="${p.name}" style="width:24px;height:24px;min-height:0;padding:0;border-radius:50%;background:${p.hex};border:2px solid ${dsState.seed.toUpperCase()===p.hex?'#fff':'rgba(255,255,255,.2)'}"></button>`).join('')}</div></div></label>
         <label style="display:grid;gap:6px"><span>Harmonia Cromática</span><select data-ds="harmony">${HARMONY_MODES.map(m=>`<option value="${m.id}" ${dsState.harmony===m.id?'selected':''}>${m.label}</option>`).join('')}</select></label>
         <label style="display:grid;gap:6px"><span>Fonte Principal (Google Fonts)</span><select data-ds="fontSans">${GOOGLE_FONTS_SANS.map(f=>`<option value="${f.name}" ${dsState.fontSans===f.name?'selected':''}>${f.name}</option>`).join('')}</select></label>
         <label style="display:grid;gap:6px"><span>Fonte Código (Mono)</span><select data-ds="fontMono">${GOOGLE_FONTS_MONO.map(f=>`<option value="${f.name}" ${dsState.fontMono===f.name?'selected':''}>${f.name}</option>`).join('')}</select></label>
       </div>
       <div><small style="display:block;margin-bottom:6px">Cor Secundária (cores fora da harmonia ficam desabilitadas):</small>
         <div style="display:flex;flex-wrap:wrap;gap:6px">
           <button type="button" data-ds-accent="" class="tribo-btn tribo-btn-xs ${!dsState.accentOverride?'tribo-btn-primary':''}">Auto</button>
           ${SEED_PRESETS.map(p=>{const ok=isHarmoniousAccent(dsState.seed,p.hex,dsState.harmony);return `<button type="button" data-ds-accent="${p.hex}" ${ok?'':'disabled'} title="${ok?p.name:'Desabilitado pela harmonia'}" style="width:24px;height:24px;min-height:0;padding:0;border-radius:6px;background:${p.hex};opacity:${ok?1:.18};border:2px solid ${dsState.accentOverride===p.hex?'#fff':'rgba(255,255,255,.2)'}"></button>`}).join('')}
         </div>
       </div>
       <label style="display:grid;gap:6px"><span>Arredondamento: <strong>${dsState.radius}px</strong></span><input type="range" min="0" max="18" value="${dsState.radius}" data-ds="radius"></label>
       <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(90px,1fr));gap:6px">
         ${[['Primária',pal.primary],['Secundária',pal.secondary],['Terciária',pal.tertiary],['Fundo',pal.bg],['Superfície',pal.surface],['Texto',pal.text]].map(([l,h])=>`<div style="font-size:11px;text-align:center"><div style="height:24px;border-radius:6px;background:${h};border:1px solid rgba(255,255,255,.15);margin-bottom:3px"></div>${l}</div>`).join('')}
       </div>
       <div><button type="button" class="tribo-btn tribo-btn-primary" data-ds-compile>Compilar e Aplicar no Sistema</button></div>
     </div>`
     panel.querySelectorAll('[data-ds]').forEach(el=>{
       el.oninput=el.onchange=()=>{dsState[el.dataset.ds]=el.dataset.ds==='radius'?Number(el.value):el.value;if(el.dataset.ds==='seed'||el.dataset.ds==='harmony')dsState.accentOverride='';render()}
     })
     panel.querySelectorAll('[data-ds-seed]').forEach(b=>{b.onclick=()=>{dsState.seed=b.dataset.dsSeed;dsState.accentOverride='';render()}})
     panel.querySelectorAll('[data-ds-accent]').forEach(b=>{b.onclick=()=>{if(!b.disabled){dsState.accentOverride=b.dataset.dsAccent;render()}}})
     const cbtn=panel.querySelector('[data-ds-compile]')
     if(cbtn)cbtn.onclick=async()=>{
       const c=generateDesignTokens(dsState)
       status.textContent='Compilando…'
       try{
         const r=await fetch('/api/design-system/compile',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({config:c.config,css_block:c.cssBlock})})
         if(!r.ok)throw Error('HTTP '+r.status)
         status.textContent='Design System compilado e aplicado em tokens.css!'
       }catch(e){status.textContent='Erro ao compilar · '+e.message}
     }
     return
   }
   panel.innerHTML=body+'<iframe title="'+t[31]+'" class="appearance-preview" sandbox="allow-same-origin"></iframe>'
   const frame=find('iframe')
   frame.onload=()=>{
     preview()
     const test=frame.contentDocument?.querySelector('button')
     if(test)test.onclick=()=>{test.textContent='✓ '+t[38]}
   }
   frame.srcdoc=`<!doctype html><link rel="stylesheet" href="/paje-ui/css/tokens.css"><style>body{margin:0;display:grid;place-items:center;height:100vh;background:var(--paje-color-bg);color:var(--paje-color-text);font:14px var(--paje-font-sans)}div{display:flex;align-items:center;gap:var(--paje-space-3);padding:var(--paje-space-4);background:var(--paje-color-surface);border:1px solid var(--paje-color-border);border-radius:var(--paje-radius-lg)}button{background:var(--paje-color-primary);border:none;border-radius:var(--paje-radius-md);padding:var(--paje-space-2);cursor:pointer}img{width:var(--tribo-icon-size)}[data-icon-style=mono] img{filter:grayscale(1)}[data-icon-style=vivid] img{filter:saturate(1.55) contrast(1.06)}</style><div>${tab===1?icons():`<strong>${tab===0?t[32]:t[33]}</strong><button>${tab===0?t[27]:t[38]}</button>`}</div>`
 }
 function preview(){
   const doc=find('iframe')?.contentDocument
   if(!doc?.head)return
   doc.documentElement.dataset.theme=draft.theme
   applyAppearance(doc,draft,draft.theme)
 }
 root.onclick=async event=>{
   const button=event.target.closest('button')
   if(!button)return
   status.textContent=''
   const {field,value}=button.dataset
   if(button.hasAttribute('data-apply')){
     if(find('[data-hex]')&&!find('[data-hex]').reportValidity())return
     root.inert=true
     status.textContent='…'
     try{
       const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(draft)})
       if(!r.ok)throw Error('HTTP '+r.status)
       status.textContent=t[29]
     }catch(e){status.textContent=t[35]+' · '+e.message}
     finally{root.inert=false}
     return
   }
   if(field==='cursor'&&value==='custom')draft.cursorColor=customColor()
   if(field)draft[field]=typeof draft[field]==='number'?Number(value):value
   if(button.hasAttribute('data-tab'))tab=Number(button.dataset.tab)
   if(button.hasAttribute('data-tab-reset')){
     if(tab===0)delete draft.palettes[draft.theme]
     const keys=[['spacing','radius'],['icons','iconSize'],['cursor','size','cursorColor']][tab]
     for(const key of keys)draft[key]=defaults()[key]
   }
   if(button.hasAttribute('data-reset'))draft=defaults()
   render()
 }
 root.oninput=e=>{
   if(e.target.matches('[data-tint],[data-hex]')){
     const input=find('[data-hex]')
     const value=e.target.value.trim()
     const color=value.startsWith('#')?value:'#'+value
     input.setCustomValidity(hex.test(color)?'':custom[3])
     if(!hex.test(color)){status.textContent=custom[3];return}
     status.textContent=''
     draft.cursorColor=color
     if(e.target!==input)input.value=color
     else find('[data-tint]').value=color
     find('[data-value=custom] img').src=pointer(color,36)
     const previous=find('.cursor-list').scrollTop
     find('.cursor-library').remove()
     gallery(panel,draft,locale)
     find('.cursor-list').scrollTop=previous
     return
   }
   const {token,option}=e.target.dataset
   if(token)(draft.palettes[draft.theme]??={})[token]=e.target.value
   if(option)draft[option]=e.target.value
   status.textContent=''
   preview()
 }
 render()
}
