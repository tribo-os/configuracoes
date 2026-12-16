const path='/api/settings/controls/desktop'
const labels={
 pt:['Ao iniciar a sessão','Área de trabalho','Aplicativos, janelas e Dock','Interface circular do Tribo','F12 alterna o modo atual sem mudar a preferência de inicialização.','Salvar','Preferência salva para o próximo acesso.','Não foi possível salvar.'],
 en:['At sign-in','Desktop','Apps, windows and Dock','Tribo circular interface','F12 switches the current mode without changing your sign-in preference.','Save','Saved for the next sign-in.','Could not save.'],
 es:['Al iniciar sesión','Escritorio','Aplicaciones, ventanas y Dock','Interfaz circular de Tribo','F12 cambia el modo actual sin modificar la preferencia de inicio.','Guardar','Guardado para el próximo inicio de sesión.','No se pudo guardar.']
}
export async function mount(root,{locale,title,esc}){
 const t=labels[locale]||labels.pt
 const res=await fetch(path,{cache:'no-store'})
 if(!res.ok)throw Error('HTTP '+res.status)
 const {mode}=await res.json()
 root.className='notice-settings wm-settings'
 root.innerHTML='<h1>'+esc(title)+'</h1><section class="panel"><h3>'+t[0]+'</h3>'+
   ['desktop','root'].map((value,i)=>'<label><span><strong>'+(i?'Root':t[1])+'</strong><br>'+t[2+i]+'</span><input type="radio" name="startup-mode" value="'+value+'" '+(mode===value?'checked':'')+'></label>').join('')+
   '<p>'+t[4]+'</p></section><footer><output role="status"></output><button data-save>'+t[5]+'</button></footer>'
 const status=root.querySelector('output')
 root.onchange=()=>{status.textContent=''}
 root.querySelector('[data-save]').onclick=async()=>{
   root.inert=true
   try{
     const mode=root.querySelector('input:checked').value
     const result=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})})
     if(!result.ok)throw Error()
     status.textContent=t[6]
   }catch{status.textContent=t[7]}
   finally{root.inert=false}
 }
}
