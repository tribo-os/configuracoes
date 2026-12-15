(()=>{
  const recent=[];
  const scrub=value=>String(value).replace(/\?[^\s]+/g,'').replace(/(password|senha|authorization|token|cookie|secret|bearer).*/ig,'…').replace(/[\w+=/-]{28,}/g,'…').slice(0,280);
  function record(event){
    recent.push(new Date().toLocaleTimeString()+'  '+scrub(event));
    if(recent.length>100)recent.shift();
  }
  for(const level of ['log','warn','error']){
    const original=console[level].bind(console);
    console[level]=(...args)=>{
      original(...args);
      record(level+' '+args.filter(v=>typeof v==='string').join(' '));
    };
  }
  addEventListener('error',e=>record(e.message||'Resource error'));
  addEventListener('unhandledrejection',e=>record(e.reason?.message||'Promise error'));
  const fetchOriginal=window.fetch.bind(window);
  window.fetch=async(input,opts)=>{
    const start=performance.now();
    const path=new URL(input.url||input,location.href).pathname;
    try{
      const response=await fetchOriginal(input,opts);
      record([response.status,opts?.method||'GET',path,Math.round(performance.now()-start)+' ms'].join(' '));
      return response;
    }catch(e){record('Error '+path+' '+e.message);throw e}
  };
  const launch=document.createElement('button');
  launch.className='paje-btn paje-btn-secondary';
  launch.id='diagnostics';
  launch.style.marginInlineStart='auto';
  const dialog=document.createElement('dialog');
  dialog.className='diagnostics';
  dialog.innerHTML='<header><strong></strong><select class="paje-input" aria-label="Logs"></select><button class="paje-btn"></button><button class="paje-btn">×</button></header><pre tabindex="0"></pre><output role="status"></output>';
  document.querySelector('.topbar').append(launch);
  document.body.append(dialog);
  const source=dialog.querySelector('select'),pre=dialog.querySelector('pre');
  const [pause,close]=dialog.querySelectorAll('button');
  const info=dialog.querySelector('output');
  for(const key of ['Tribo','Console','EventBus','API','Firefox','Xorg','FreeBSD'])source.add(new Option(key,key));
  let timer,paused=false,sequence=0;
  const words=()=>({
    en:['Diagnostics','Pause','Resume','Close','No recent events','Settings console','Updated'],
    es:['Diagnóstico','Pausar','Continuar','Cerrar','Sin eventos recientes','Consola de configuración','Actualizado']
  })[document.documentElement.lang.slice(0,2)]||['Diagnóstico','Pausar','Retomar','Fechar','Sem eventos recentes','Console de Configurações','Atualizado'];
  function language(){
    const text=words();
    launch.textContent=dialog.querySelector('strong').textContent=text[0];
    pause.textContent=text[paused?2:1];close.setAttribute('aria-label',text[3]);
    launch.title=text[5];
  }
  new MutationObserver(language).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  language();
  async function poll(){
    clearTimeout(timer);
    const run=++sequence;
    if(!dialog.open||paused)return;
    try{
      const response=await fetchOriginal('/api/settings/controls/logs',{cache:'no-store'});
      if(!response.ok)throw Error('HTTP '+response.status);
      const data=await response.json();
      if(run!==sequence)return;
      const bus=(parent.triboBusErrors||[]).map(e=>new Date(e.time).toLocaleTimeString()+'  '+scrub(e.event)+' · '+scrub(e.message));
      const lines=source.value==='Console'?recent:source.value==='EventBus'?bus:data[source.value] || [];
      const bottom=pre.scrollHeight-pre.clientHeight-pre.scrollTop<16;
      pre.textContent=lines.join('\n')||words()[4];
      if(bottom)pre.scrollTop=pre.scrollHeight;
      info.textContent=words()[6]+' · '+new Date().toLocaleTimeString();
    }catch(e){
      info.textContent=scrub(e.message);
      pre.textContent=source.value==='Console'?recent.join('\n'):'';
    }
    if(run===sequence)timer=setTimeout(poll,2000);
  }
  launch.onclick=()=>{dialog.showModal();paused=false;language();poll()};
  source.onchange=()=>{pre.textContent='';paused=false;language();poll()};
  pause.onclick=()=>{paused=!paused;language();poll()};
  close.onclick=()=>dialog.close();
  dialog.onclose=()=>{++sequence;clearTimeout(timer)};
})();
