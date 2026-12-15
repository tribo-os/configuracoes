export async function mount(root,{locale,title,esc}){
  const [output,input,volume,mute,missing,disconnected,failed,refresh]=({
    pt:['Saída padrão','Entrada padrão','Volume','Silenciar','Nenhum dispositivo','Desconectado','Não foi possível ajustar o áudio','Atualizar dispositivos'],
    en:['Default output','Default input','Volume','Mute','No device','Disconnected','Audio change failed','Refresh devices'],
    es:['Salida predeterminada','Entrada predeterminada','Volumen','Silenciar','Sin dispositivos','Desconectado','No se pudo ajustar el audio','Actualizar dispositivos']
  })[locale];
  root.innerHTML=`<header class="section-heading"><h1>${esc(title)}</h1></header>
    <div class="preference-column sound-controls"></div><button class="paje-btn paje-btn-secondary">${refresh}</button><output role="status"></output>`;
  const list=root.querySelector('.preference-column');
  const status=root.querySelector('output');
  const reload=root.querySelector('button');
  let busy=false;
  async function update(body){
    if(busy)return;
    busy=true;
    reload.disabled=true;
    status.textContent='…';
    list.inert=true;
    try{
      const options=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'};
      const response=await fetch('/api/audio',options);
      if(!response.ok)throw Error('HTTP '+response.status);
      const devices=await response.json();
      list.replaceChildren();
      for(const kind of ['sink','source']){
        const group=devices.filter(d=>d.kind===kind);
        const current=group.find(d=>d.default);
        const heading=kind==='sink'?output:input;
        const panel=document.createElement('section');
        panel.className='panel';
        panel.innerHTML=`<h2>${heading}</h2><select class="paje-input" style="width:100%" aria-label="${heading}"></select>`;
        list.append(panel);
        const select=panel.querySelector('select');
        if(!current)select.add(new Option(missing,'',true,true));
        for(const device of group){
          const option=new Option(device.label+(device.connected===false?' · '+disconnected:''),device.name,false,device.default);
          option.disabled=device.connected===false;
          select.add(option);
        }
        select.disabled=!group.length;
        select.onchange=()=>select.value&&update({kind,name:select.value,default:true});
        if(!current||current.connected===false)continue;
        const controls=document.createElement('div');
        controls.innerHTML=`<label class="setting-row">${volume}<input type="range" min="0" max="100"><strong></strong></label>
          <label class="setting-row">${mute}<input class="toggle" type="checkbox" role="switch"></label>`;
        panel.append(controls);
        const [range,toggle]=controls.querySelectorAll('input');
        range.value=current.volume;
        range.oninput=()=>controls.querySelector('strong').textContent=range.value+'%';
        range.oninput();
        toggle.checked=current.mute;
        const change=values=>update({kind,name:current.name,...values});
        range.onchange=()=>change({volume:Number(range.value)});
        toggle.onchange=()=>change({mute:toggle.checked});
      }
      status.textContent='';
    }catch(error){
      list.replaceChildren();
      status.textContent=failed+' · '+error.message;
    }finally{
      busy=false;
      reload.disabled=false;
      list.inert=false;
    }
  }
  reload.onclick=()=>update();
  await update();
}
