const spaces={
 pt:['Áreas de trabalho','Abrir visão geral','Arraste uma janela para uma área na faixa superior. Use + para criar até oito áreas nesta sessão. Ao remover uma área, as janelas vão para a área vizinha.','Visão geral','Alternar área','Voltar ao desktop'],
 en:['Workspaces','Open overview','Drag a window to a space at the top. Use + to create up to eight spaces for this session. Removing a space moves windows to a neighboring space.','Overview','Switch space','Back to desktop'],
 es:['Escritorios','Abrir vista general','Arrastra una ventana a un escritorio de la fila superior. Usa + para crear hasta ocho escritorios en esta sesión. Al eliminar uno, sus ventanas pasan al escritorio vecino.','Vista general','Cambiar escritorio','Volver al escritorio']
}
import {strings,layouts} from './window-layouts.js'
const endpoint='/api/settings/controls/windows'
const labels={
 pt:'Comportamento|Organização automática|Foco da janela|Ao clicar|Ao passar o mouse|Duplo clique no título|Maximizar ou restaurar|Minimizar|Sem ação|Botões da janela|Esquerda|Direita|Abrir janelas|Em cascata|Centralizadas|Encaixar ao arrastar para as bordas|Mostrar prévia do encaixe|Dividir em quatro nos cantos|Espaçamento|Arraste pelo título até um canto para ocupar um quarto da tela, até a borda inferior para ocupar a metade de baixo ou até o centro do topo para maximizar. Super + ←/→ encaixa nas laterais. Super + ↑ maximiza. Super + ↓ restaura ou minimiza. Super + Shift + seta move ou troca as janelas encaixadas.|Salvar|Restaurar padrões|Alterações salvas|Não foi possível salvar|Alterações não salvas',
 en:'Behavior|Automatic layout|Window focus|Click|Hover|Double-click title bar|Maximize or restore|Minimize|No action|Window controls|Left|Right|Open windows|Cascade|Centered|Snap at screen edges|Show snap preview|Quarter tiles in corners|Gap|Drag to a corner for a quarter, the bottom for half or top center to maximize. Super + ←/→ snaps to a side. Super + ↑ maximizes. Super + ↓ restores or minimizes. Super + Shift + arrow moves or swaps tiles.|Save|Restore defaults|Saved|Could not save|Unsaved changes',
 es:'Comportamiento|Organización automática|Foco de ventana|Al hacer clic|Al pasar el ratón|Doble clic en el título|Maximizar o restaurar|Minimizar|Sin acción|Botones|Izquierda|Derecha|Abrir ventanas|En cascada|Centradas|Ajustar al arrastrar a los bordes|Mostrar vista previa|Dividir en cuatro en las esquinas|Separación|Arrastra a una esquina para ocupar un cuarto, abajo para la mitad inferior o al centro superior para maximizar. Super + ←/→ acopla a los lados. Super + ↑ maximiza. Super + ↓ restaura o minimiza. Super + Shift + flecha mueve o intercambia ventanas.|Guardar|Restablecer|Guardado|No se pudo guardar|Cambios sin guardar'
}
export async function mount(root,{title,locale,esc}){
 const t=(labels[locale]||labels.pt).split('|')
 const text=(strings[locale]||strings.pt).split('|')
 const defaults={restoreSession:false,focus:'click',double:'maximize',buttons:'left',opening:'cascade',snap:true,preview:true,corners:true,gap:8,remember:true,dividers:true,horizontal:50,vertical:50,layouts:[]}
 const response=await fetch(endpoint,{cache:'no-store'})
 if(!response.ok)throw Error('HTTP '+response.status)
 let draft={...defaults,layouts:[],...await response.json()},tab=0
 root.className='notice-settings wm-settings'
 root.innerHTML='<h1>'+esc(title)+'</h1><nav></nav><section class="panel"></section><footer><button data-reset>'+t[21]+'</button><output role="status"></output><button data-save>'+t[20]+'</button></footer>'
 const $=s=>root.querySelector(s)
 const status=$('output')
 function choices(key,values,start,current){
   return values.map((value,i)=>'<button data-key="'+key+'" data-value="'+value+'" aria-pressed="'+(value===current)+'">'+t[start+i]+'</button>').join('')
 }
 function render(){
   $('nav').innerHTML=choices('tab',[0,1],0,tab)
   $('nav').innerHTML+='<button data-key="tab" data-value="2" aria-pressed="'+(tab===2)+'">'+text[0]+'</button>'
   const words=spaces[locale]||spaces.pt
   $('nav').innerHTML+='<button data-key="tab" data-value="3" aria-pressed="'+(tab===3)+'">'+words[0]+'</button>'

   if(tab===3){
     const [label,hint]=({
       pt:['Restaurar áreas e janelas ao entrar','Reabre os aplicativos web do Tribo na última posição, inclusive após uma queda de energia. Não recupera edições não salvas. Desativar e salvar apaga a sessão guardada.'],
       en:['Restore workspaces and windows at sign-in','Reopens Tribo web apps in their last positions, even after a power outage. Unsaved edits are not restored. Turn off and save to delete the saved session.'],
       es:['Restaurar escritorios y ventanas al iniciar sesión','Vuelve a abrir las aplicaciones web de Tribo en su posición anterior, incluso después de un corte de energía. No recupera cambios sin guardar. Desactiva y guarda para borrar la sesión.']
     })[locale]||['Restore workspaces','']
     $('section').innerHTML='<label><strong>'+label+'</strong><input type="checkbox" data-option="restoreSession" '+(draft.restoreSession?'checked':'')+'></label><p>'+hint+'</p><p>'+words[2]+'</p>'+['Super + Ctrl + ↑','Super + Ctrl + ← / →','Esc'].map((key,i)=>'<div><strong>'+words[3+i]+'</strong><kbd>'+key+'</kbd></div>').join('')+'<button data-overview>'+words[1]+'</button>'
     return
   }
   if(tab===2)return layouts($('section'),draft,text,()=>status.textContent=t[24])
   if(!tab){
     const fields=[['focus',2,['click','hover']],['double',5,['maximize','minimize','none']],['buttons',9,['left','right']],['opening',12,['cascade','center']]]
     $('section').innerHTML=fields.map(([key,i,values])=>'<div><strong>'+t[i]+'</strong><div class="notice-choices">'+choices(key,values,i+1,draft[key])+'</div></div>').join('')
     $('section').innerHTML+='<label>'+text[1]+'<input type="checkbox" data-option="remember" '+(draft.remember?'checked':'')+'></label>'
     return
   }
   $('section').innerHTML='<p>'+t[19]+'</p>'+['snap','preview','corners'].map((key,i)=>'<label>'+t[15+i]+'<input type="checkbox" data-option="'+key+'" '+(draft[key]?'checked ':'')+(i&&!draft.snap?'disabled':'')+'></label>').join('')+
    '<label>'+t[18]+'<input type="range" min="0" max="24" value="'+draft.gap+'" '+(!draft.snap?'disabled':'')+'><span>'+draft.gap+' px</span></label>'+
    '<label>'+text[2]+'<input type="checkbox" data-option="dividers" '+(draft.dividers?'checked ':'')+(!draft.snap?'disabled':'')+'></label><p>'+text[8]+'</p>'
 }
 root.oninput=({target})=>{
   if(target.type==='range'){
     draft.gap=target.valueAsNumber
     target.nextElementSibling.textContent=draft.gap+' px'
   }else if(target.dataset.option){
     draft[target.dataset.option]=target.checked
     if(target.dataset.option==='snap')render()
   }else return
   status.textContent=t[24]
 }
 root.onclick=async e=>{
   const b=e.target.closest('button')
   if(!b)return
   const d=b.dataset
   if(d.key==='tab'){tab=Number(d.value);render();return}
   if('overview' in d){
     const {globalEventBus}=await import('/paje-ui/js/core/EventBus.js')
     globalEventBus.emit('tribo:space',{action:'show'})
     return
   }
   if('save' in d){
     root.inert=true
     try{
       const result=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(draft)})
       if(!result.ok)throw Error()
       draft=await result.json()
       status.textContent=t[22]
     }catch{status.textContent=t[23]}
     finally{root.inert=false}
     return
   }
   if('reset' in d)draft={...defaults,layouts:draft.layouts}
   else if(d.key)draft[d.key]=d.value
   else return
   status.textContent=t[24]
   render()
 }
 const sync=e=>{
   if(!root.isConnected){parent.removeEventListener('tribo:split-saved',sync);return}
   if(status.textContent===t[24])return
   Object.assign(draft,e.detail)
   if(tab===2)render()
 }
 parent.addEventListener('tribo:split-saved',sync)
 render()
}
