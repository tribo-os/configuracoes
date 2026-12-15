export async function mount(root,{locale,title,esc,id}){
  const lang={pt:0,en:1,es:2}[locale]??0;
  const t=(...options)=>options[lang];
  const url='/api/settings/controls/'+id;
  const save=t('Salvar','Save','Guardar');
  const refresh=t('Atualizar','Refresh','Actualizar');
  const yes=t('Sim','Yes','Sí'),no=t('Não','No','No');
  const row=(label,value)=>`<div class="setting-row"><span>${esc(label)}</span><strong>${esc(value??'—')}</strong></div>`;
  const field=(label,input)=>`<label class="setting-row"><span>${esc(label)}</span>${input}</label>`;
  const select=(name,options,value)=>`<select class="paje-input" name="${name}">${Object.entries(options).map(([key,label])=>
    `<option value="${esc(key)}" ${key===value?'selected':''}>${esc(label)}</option>`).join('')}</select>`;
  const toggle=(name,checked)=>`<input type="checkbox" class="toggle" role="switch" name="${name}" ${checked?'checked':''}>`;
  const number=(name,value,min,max)=>`<input type="number" class="paje-input minutes" required name="${name}" min="${min}" max="${max}" value="${value}">`;
  root.className='os-controls';
  root.innerHTML=`<header class="section-heading"><h1>${esc(title)}</h1><button class="paje-btn paje-btn-secondary">${refresh}</button></header><div data-sections></div><output role="status"></output>`;
  const area=root.querySelector('[data-sections]'),status=root.querySelector('output');
  const panel=(heading,html,serialize)=>{
    const form=document.createElement('form');
    form.className='panel';
    form.innerHTML=`<h2>${esc(heading)}</h2>${html}`;
    if(serialize){
      const button=document.createElement('button');
      button.className='paje-btn paje-btn-primary';
      button.textContent=save;
      form.append(button);
      form.onsubmit=e=>{e.preventDefault();request(serialize(form.elements))};
    }
    area.append(form);
    return form;
  };
  function network(data){
    for(const device of data.interfaces){
      panel(device.name,row(t('Estado','Status','Estado'),device.status)+row(t('Conexão','Link','Conexión'),device.media)+
        row('IP',device.addresses.join(' · '))+row('Gateway',data.gateway));
    }
    panel('DNS',row(t('Em uso','In use','En uso'),data.active.join(' · '))+
      field(t('Servidores preferidos','Preferred servers','Servidores preferidos'),`<input class="paje-input" name="dns" value="${esc(data.dns.join(', '))}">`)+
      `<p>${t('Até três endereços IP separados por vírgula. Deixe vazio para voltar ao DNS da rede.','Up to three comma-separated IP addresses. Clear for network defaults.','Hasta tres direcciones IP separadas por coma. Vacía para usar el DNS de la red.')}</p>`,
      f=>({dns:f.dns.value.split(',').map(s=>s.trim()).filter(Boolean)}));
  }
  function mouse(data){
    const labels={natural:t('Rolagem natural','Natural scrolling','Desplazamiento natural'),left:t('Botão direito como principal','Right button as primary','Botón derecho como principal'),tap:t('Toque para clicar','Tap to click','Tocar para hacer clic')};
    if(!data.length)area.textContent=t('Nenhum dispositivo compatível','No supported devices','No hay dispositivos compatibles');
    for(const dev of data){
      const options=Object.keys(labels).filter(k=>k in dev);
      const speed='speed' in dev?field(t('Velocidade','Speed','Velocidad'),`<input type="range" min="-100" max="100" name="speed" value="${Math.round(dev.speed*100)}"><strong></strong>`):'';
      const form=panel(dev.name,speed+options.map(k=>field(labels[k],toggle(k,dev[k]))).join(''),f=>({
        name:dev.name,...(speed?{speed:Number(f.speed.value)/100}:{}),...Object.fromEntries(options.map(k=>[k,f[k].checked]))}));
      if(speed){
        const slider=form.elements.speed;
        slider.oninput=()=>form.querySelector('strong').textContent=slider.value;
        slider.oninput();
      }
    }
  }
  function keyboard(data){
    panel(t('Digitação','Typing','Escritura'),field('Layout',select('layout',data.layouts,data.layout))+
      field(t('Repetir teclas','Repeat keys','Repetir teclas'),toggle('repeat',data.repeat))+
      field(t('Atraso (ms)','Delay (ms)','Retardo (ms)'),number('delay',data.delay,200,2000))+
      field(t('Teclas por segundo','Keys per second','Teclas por segundo'),number('rate',data.rate,1,60)),
      f=>({layout:f.layout.value,repeat:f.repeat.checked,delay:Number(f.delay.value),rate:Number(f.rate.value)}));
    panel(t('Testar teclado','Test keyboard','Probar teclado'),'<input class="paje-input" aria-label="ABC" autocomplete="off" placeholder="ABC 123">').onsubmit=e=>e.preventDefault();
  }
  let timer;
  function datetime(data){
    const form=panel(t('Relógio do sistema','System clock','Reloj del sistema'),
      row(t('Hora local','Local time','Hora local'),data.now)+
      field(t('Fuso horário','Time zone','Zona horaria'),select('zone',Object.fromEntries(data.zones.map(z=>[z,z])),data.zone))+
      field(t('Sincronização automática','Automatic synchronization','Sincronización automática'),toggle('ntp',data.ntp))+
      row(t('Serviço NTP ativo','NTP service running','Servicio NTP activo'),data.running?yes:no),
      f=>({zone:f.zone.value,ntp:f.ntp.checked}));
    const start=performance.now(),base=Date.parse(data.now);
    const fmt=new Intl.DateTimeFormat(locale,{timeZone:data.zone,dateStyle:'short',timeStyle:'medium'});
    const tick=()=>{
      if(!root.isConnected)return;
      form.querySelector('strong').textContent=fmt.format(new Date(base+performance.now()-start));
      timer=setTimeout(tick,1000);
    };
    tick();
  }
  let pending=false;
  async function request(body){
    if(pending)return;
    pending=true;root.inert=true;status.textContent='…';
    try{
      const response=await fetch(url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'});
      if(!response.ok){
        const info=await response.json().catch(()=>({}));
        throw Error(response.status+' '+(typeof info.detail==='string'?info.detail:''));
      }
      const data=await response.json();
      clearTimeout(timer);area.replaceChildren();
      ({network,mouse,keyboard,datetime})[id](data);
      status.textContent=body?t('Alterações salvas','Changes saved','Cambios guardados'):'';
    }catch(e){status.textContent=t('Falha','Error','Error')+' · '+e.message}
    finally{pending=false;root.inert=false}
  }
  root.querySelector('button').onclick=()=>request();
  await request();
}
