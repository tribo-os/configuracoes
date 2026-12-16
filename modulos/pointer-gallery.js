import {pointer,hotspot} from '/paje-ui/js/core/Appearance.js'

const groups=[
 ['Navegação|Navigation|Navegación','default pointer help context-menu','Seleção|Link|Ajuda|Menu','Select|Link|Help|Menu','Selección|Enlace|Ayuda|Menú','Aponte para um item, link ou menu.|Point at an item, link or menu.|Señala un elemento, enlace o menú.'],
 ['Atividade|Activity|Actividad','progress wait','Em segundo plano|Carregando','Background task|Loading','En segundo plano|Cargando','A seta permite continuar. O círculo indica espera.|The arrow lets you continue. The ring means wait.|La flecha permite continuar. El círculo indica espera.'],
 ['Arrastar e soltar|Drag and drop|Arrastrar y soltar','grab grabbing move copy alias no-drop not-allowed','Arrastar|Arrastando|Mover|Copiar|Criar atalho|Soltar bloqueado|Proibido','Drag|Dragging|Move|Copy|Shortcut|Cannot drop|Forbidden','Arrastrar|Arrastrando|Mover|Copiar|Crear acceso|No soltar|Prohibido','Segure a peça, mova e solte na prévia.|Hold, move and release the tile in the preview.|Mantén pulsada la pieza, muévela y suéltala.'],
 ['Edição e zoom|Editing and zoom|Edición y zoom','text vertical-text cell crosshair zoom-in zoom-out','Texto|Vertical|Célula|Mira|Ampliar|Reduzir','Text|Vertical|Cell|Crosshair|Zoom in|Zoom out','Texto|Vertical|Celda|Mira|Acercar|Alejar','Seleção de texto, células e pontos precisos.|Select text, cells or exact points.|Selecciona texto, celdas o puntos.'],
 ['Redimensionar|Resize|Redimensionar','ew-resize ns-resize nwse-resize nesw-resize col-resize row-resize','Largura|Altura|Diagonal ↘|Diagonal ↗|Colunas|Linhas','Width|Height|Diagonal ↘|Diagonal ↗|Columns|Rows','Ancho|Alto|Diagonal ↘|Diagonal ↗|Columnas|Filas','Ajuste janelas, colunas e linhas.|Resize windows, columns and rows.|Ajusta ventanas, columnas y filas.'],
 ['Bordas e cantos|Edges and corners|Bordes y esquinas','n-resize ne-resize e-resize se-resize s-resize sw-resize w-resize nw-resize','Topo|Superior dir.|Direita|Inferior dir.|Base|Inferior esq.|Esquerda|Superior esq.','Top|Top right|Right|Bottom right|Bottom|Bottom left|Left|Top left','Arriba|Sup. derecha|Derecha|Inf. derecha|Abajo|Inf. izquierda|Izquierda|Sup. izquierda','Cada seta indica uma borda ou canto da janela.|Each arrow points to a window edge or corner.|Cada flecha señala un borde o esquina.']
]

export function gallery(panel,draft,locale){
 const i=({pt:0,en:1,es:2})[locale]||0
 const translate=s=>s.split('|')[i]
 const theme=draft.cursor==='custom'?draft.cursorColor:draft.cursor
 const native=theme==='system'
 const section=document.createElement('div')
 section.className='cursor-library'
 section.innerHTML='<aside><div class="cursor-stage"><img alt="" draggable="false"></div><strong></strong><p></p><small></small></aside><div class="cursor-list"></div>'
 const stage=section.querySelector('.cursor-stage'), picture=stage.firstChild
 const list=section.querySelector('.cursor-list')
 const records=new Map()
 let active,drag,frame=0
 const image=(kind,size,step=0)=>pointer(native?'graphite':theme,size,kind,step)
 function css(kind){
   if(native)return kind
   const [x,y]=hotspot(kind,draft.size)
   return 'url("'+image(kind,draft.size,frame)+'") '+x+' '+y+', '+kind
 }
 function show(kind){
   const item=records.get(kind)
   active=kind
   panel.dataset.sampleKind=kind
   for(const [id,record] of records)record.el.setAttribute('aria-pressed',String(kind===id))
   section.querySelector('strong').textContent=item.label
   section.querySelector('p').textContent=item.hint
   section.querySelector('small').textContent=native?translate('Amostras em Grafite. Passe o mouse para ver o cursor do sistema.|Graphite samples. Hover to see your system cursor.|Muestras en Grafito. Pasa el ratón para ver el cursor del sistema.'):kind+' · '+draft.size+' px'
   picture.src=image(kind,64,frame)
   stage.style.cursor=css(kind)
   stage.classList.toggle('drag-test',['grab','grabbing','move'].includes(kind))
 }
 for(const group of groups){
   const heading=document.createElement('h3')
   heading.textContent=translate(group[0])
   const row=document.createElement('div')
   list.append(heading,row)
   group[1].split(' ').forEach((kind,n)=>{
     const el=document.createElement('button')
     el.type='button'
     const label=group[i+2].split('|')[n]
     el.title=label+' · '+kind
     el.style.cursor=css(kind)
     el.dataset.kind=kind
     const img=document.createElement('img')
     img.alt=''
     img.src=image(kind,draft.size)
     const name=document.createElement('span')
     name.textContent=label
     el.append(img,name)
     row.append(el)
     records.set(kind,{el,img,label,hint:translate(group[5])})
     el.onclick=e=>{e.stopPropagation();picture.style.transform='';show(kind)}
     el.onfocus=()=>show(kind)
   })
 }
 stage.onpointerdown=e=>{
   if(!stage.classList.contains('drag-test'))return
   stage.setPointerCapture(e.pointerId)
   drag=[e.clientX,e.clientY]
   show('grabbing')
 }
 stage.onpointermove=e=>{
   if(!drag)return
   const limit=(n,max)=>Math.min(max,Math.max(-max,n))
   const x=limit(e.clientX-drag[0],stage.clientWidth/2-32)
   const y=limit(e.clientY-drag[1],stage.clientHeight/2-32)
   picture.style.transform='translate('+x+'px,'+y+'px)'
 }
 stage.onlostpointercapture=()=>{drag=null;picture.style.transform='';show('grab')}
 panel.append(section)
 show(panel.dataset.sampleKind||'grab')
 if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
   const timer=setInterval(()=>{
     if(!section.isConnected)return clearInterval(timer)
     if(document.hidden)return
     frame=(frame+1)%12
     for(const kind of ['wait','progress']){
       const {img,el}=records.get(kind)
       img.src=image(kind,draft.size,frame)
       el.style.cursor=css(kind)
       if(active===kind){
         picture.src=image(kind,64,frame)
         stage.style.cursor=css(kind)
       }
     }
   },90)
 }
}
