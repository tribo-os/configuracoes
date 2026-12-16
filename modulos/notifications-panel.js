import {globalEventBus as bus} from '/paje-ui/js/core/EventBus.js'
import {notificationDefaults,colorTokens} from '/paje-ui/js/components/PajeToast.js'
const api='/api/settings/controls/notifications'
const labels={
 pt:'Exibição|Cores|Posição na tela|Superior|Meio|Inferior|Esquerda|Centro|Direita|Fechamento|Temporizador|Confirmar com OK|Fechar pelo ×|Segundos|Animação|Deslizar|Esmaecer|Sem animação|Informação|Sucesso|Alerta|Erro|Fundo|Usar tema|Restaurar padrões|Salvar|Testar cascata|Testar modal|Preferências salvas|Você recebeu uma mensagem.|Arquivo salvo no Workspace.|Pouco espaço disponível.|Não foi possível abrir o arquivo.|Deseja continuar?|Teste de confirmação|Título|Mensagem|Falha ao salvar|Testar no desktop|Há alterações não salvas.',
 en:'Display|Colors|Screen position|Top|Middle|Bottom|Left|Center|Right|Dismissal|Timer|Confirm with OK|Close with ×|Seconds|Animation|Slide|Fade|None|Information|Success|Warning|Error|Background|Use theme|Restore defaults|Save|Test stack|Test modal|Preferences saved|You received a message.|File saved to Workspace.|Low disk space.|Could not open file.|Continue?|Confirmation test|Title|Message|Could not save|Test on desktop|Unsaved changes.',
 es:'Visualización|Colores|Posición en pantalla|Superior|Medio|Inferior|Izquierda|Centro|Derecha|Cierre|Temporizador|Confirmar con OK|Cerrar con ×|Segundos|Animación|Deslizar|Desvanecer|Ninguna|Información|Éxito|Alerta|Error|Fondo|Usar tema|Restablecer|Guardar|Probar cascada|Probar modal|Preferencias guardadas|Recibiste un mensaje.|Archivo guardado en Workspace.|Poco espacio disponible.|No se pudo abrir el archivo.|¿Continuar?|Prueba de confirmación|Título|Mensaje|Error al guardar|Probar en el escritorio|Cambios sin guardar.'
}
const types=Object.keys(colorTokens)
const positions=['top','middle','bottom'].flatMap(y=>['left','center','right'].map(x=>y+'-'+x))
export async function mount(root,{title,locale,esc}){
 const t=(labels[locale]||labels.pt).split('|')
 const response=await fetch(api,{cache:'no-store'})
 if(!response.ok)throw Error('HTTP '+response.status)
 let draft=await response.json(),tab=0,sample=0
 root.className='notice-settings'
 const buttons=(values,group,offset,selected)=>values.map((value,i)=>'<button type="button" data-'+group+'="'+value+'" aria-pressed="'+(value===selected)+'">'+t[i+offset]+'</button>').join('')
 root.innerHTML='<h1>'+esc(title)+'</h1><nav></nav><div class="notice-layout"><section class="panel notice-fields"></section><aside class="panel"><h3>'+t[38]+'</h3><label>'+t[35]+'<input data-title maxlength="120" placeholder="'+t[18]+'"></label><label>'+t[36]+'<textarea data-message maxlength="900" rows="3" placeholder="'+t[29]+'"></textarea></label><div class="notice-tests"><button data-test="single">'+['Testar aviso','Test notification','Probar aviso'][Math.max(0,['pt','en','es'].indexOf(locale))]+'</button><button data-test="stack">'+t[26]+'</button><button data-test="modal">'+t[27]+'</button></div></aside></div><footer><button data-reset>'+t[24]+'</button><output role="status"></output><button data-save>'+t[25]+'</button></footer>'
 const $=s=>root.querySelector(s)
 const fields=$('.notice-fields'), status=$('output')
 const positionLabel=i=>t[3+Math.floor(i/3)]+' · '+t[6+i%3]
 function test(kind){
   if($('input[type=number]')?.reportValidity()===false)return
   const testProfile=JSON.stringify(draft)
   const title=$('[data-title]').value.trim()
   const message=$('[data-message]').value.trim()
   if(kind==='modal'){
     bus.emit('tribo:modal',{testProfile,title:title||t[34],message:message||t[33]})
     return
   }
   const show=i=>bus.emit('tribo:notify',{testProfile,type:types[i],title:title||t[18+i],message:message||t[29+i]})
   if(kind==='stack')types.slice(0,4).forEach((_,i)=>show(i))
   else show(sample)
 }
 function render(){
   $('nav').innerHTML=buttons([0,1],'tab',0,tab)
   if(!tab){
     fields.innerHTML='<h3>'+t[2]+'</h3><div class="notice-screen">'+positions.map((pos,i)=>'<button data-pos="'+pos+'" title="'+positionLabel(i)+'" aria-label="'+positionLabel(i)+'" aria-pressed="'+(pos===draft.position)+'"><span></span></button>').join('')+'</div><small>'+positionLabel(positions.indexOf(draft.position))+'</small><h3>'+t[9]+'</h3><div class="notice-choices">'+buttons(['timer','confirm','close'],'mode',10,draft.mode)+'</div><label>'+t[13]+' <input type="number" min="1" max="60" required value="'+draft.seconds+'" '+(draft.mode==='timer'?'':'disabled')+'></label><h3>'+t[14]+'</h3><div class="notice-choices">'+buttons(['slide','fade','none'],'anim',15,draft.animation)+'</div>'
   }else{
     const style=getComputedStyle(root)
     fields.innerHTML=types.map((key,i)=>{
       const token=style.getPropertyValue('--paje-color-'+colorTokens[key]).trim()
       const color=draft.colors[key]||token
       return '<div class="notice-color"><input aria-label="'+t[18+i]+'" type="color" data-color="'+key+'" value="'+(/^#[\da-f]{6}$/i.test(color)?color:'#808080')+'"><button data-example="'+i+'">'+t[18+i]+'</button><button data-token="'+key+'" '+(!draft.colors[key]?'disabled':'')+'>'+t[23]+'</button></div>'
     }).join('')
   }
 }
 function changed(){
   status.textContent=t[39]
 }
 root.oninput=e=>{
   const input=e.target
   if(input.type==='color'){
     const key=input.dataset.color
     draft.colors[key]=input.value
     sample=Math.min(3,types.indexOf(key))
     if(key==='background')sample=0
     input.parentNode.lastElementChild.disabled=false
   }else if(input.type==='number'){
     if(!input.validity.valid){input.reportValidity();return}
     draft.seconds=input.valueAsNumber
   }else return
   changed()
 }
 root.onclick=async e=>{
   const b=e.target.closest('button')
   if(!b||b.closest('paje-toast'))return
   const d=b.dataset
   if('tab' in d){tab=Number(d.tab);render();return}
   if('example' in d){sample=Number(d.example)%4;test('single');return}
   if('test' in d)return test(d.test)
   if('save' in d){
     if($('input[type=number]')?.reportValidity()===false)return
     root.inert=true;status.textContent='…'
     try{
       const res=await fetch(api,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(draft)})
       if(!res.ok)throw Error('HTTP '+res.status)
       draft=await res.json()
       parent.dispatchEvent(new parent.CustomEvent('tribo:notifications-profile',{detail:draft}))
       status.textContent=t[28]
         }catch(error){status.textContent=t[37]+' · '+error.message}
     finally{root.inert=false}
     return
   }
   if(d.pos)draft.position=d.pos
   else if(d.mode)draft.mode=d.mode
   else if(d.anim)draft.animation=d.anim
   else if(d.token)draft.colors[d.token]=''
   else if('reset' in d)draft=notificationDefaults()
   else return
   changed();render()
 }
 render()
}
