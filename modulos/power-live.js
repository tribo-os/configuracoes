const backgrounds={'Tribo':'tribo','Fundo do desktop':'desktop','Fundo escuro':'dark'}
const wallpaper={
  tribo:'url("/paje-branding/output/wallpapers/master/shamanic_constellation.png")',
  desktop:'url("/desktop/wallpaper.png")',
  dark:'none'
}
const label=m=>Number(m)?m+' min':'Nunca'
const minutes=v=>v==='Nunca'?0:Number.parseInt(v,10)

async function legacy(path,body){
  const response=await fetch('/api/settings/'+path,{
    cache:'no-store',
    ...(body?{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  })
  if(!response.ok)throw Error('Não foi possível acessar a política da sessão. Confira a autenticação local.')
  return response.json()
}

export async function load(c){
  if(!['power','lock'].includes(c.current))return
  const [appearance,policy,hardware]=await Promise.all([
    c.api('/lock/appearance'),legacy('policy'),legacy('energy').catch(()=>({}))
  ])
  Object.assign(c.s,{
    lockPolicy:policy,lockHardware:hardware,lockDelay:label(policy.idle_minutes),
    lockWallpaper:Object.keys(backgrounds).find(k=>backgrounds[k]===appearance.wallpaper),
    lockBlur:appearance.blur, lockClock:appearance.show_clock,lockDate:appearance.show_date,
    lockTime:appearance.hour12?'12 horas':'24 horas',lockAccount:appearance.show_account,
    lockName:appearance.account
  })
}

function power(c){
  const {s,row,box,note,title,link,badge}=c
  const hw=s.lockHardware
  const info=hw.ac==='1'?'Energia externa':hw.ac==='0'?'Bateria':'Fonte não identificada'
  return c.hero('power','Energia',info,Number(hw.battery)>=0&&hw.battery!=null?badge(hw.battery+'%'):'')+
    note('O painel não agenda desligamento de tela, parada de disco, suspensão ou hibernação.')+
    title('Tela e armazenamento')+box(row('Apagar tela','Temporizador do Tribo',badge('Não agendado')),row('Colocar disco em espera','Temporizador do Tribo',badge('Não agendado')))+
    title('Computador')+box(row('Suspender','Estados ACPI · '+c.encode(hw.sleep||'indisponíveis'),badge('Não agendado')),row('Hibernar','',badge('Não agendado')),
      row('Bloqueio por inatividade',s.lockDelay,link('Configurar','lock')))
}

function lock(c){
  const {s,row,btn,box,link,select,toggle,tabs,note}=c
  const now=new Date()
  const clock=now.toLocaleTimeString('pt-BR',{hour:'2-digit',minute:'2-digit',hour12:s.lockTime==='12 horas'})
  const sample='<section class="screen" style="--blur:'+Number(s.lockBlur)+'px;--wall:'+wallpaper[backgrounds[s.lockWallpaper]]+'"><div>'+
    (s.lockClock?'<div class="time">'+clock+'</div>':'')+
    (s.lockDate?'<p>'+now.toLocaleDateString('pt-BR',{dateStyle:'full'})+'</p>':'')+
    (s.lockAccount?'<h2>'+c.encode(s.lockName||'Conta atual')+'</h2>':'')+
    '</div></section>'
  const delay=label(s.lockPolicy.idle_minutes)
  const local=location.protocol==='http:' && location.host==='127.0.0.1:8000'
  const interval=local?select('lockDelay','Bloquear por inatividade','Nunca mantém a sessão aberta até o bloqueio manual.',
    [...new Set([0,1,5,10,15,30,60,s.lockPolicy.idle_minutes])].sort((a,b)=>a-b).map(label)):
    row('Bloquear por inatividade','Ajuste disponível no computador local.',c.badge(delay))
  return tabs('Comportamento','Aparência','Privacidade','Sessões')+[
    box(interval,row('Bloqueio manual',local?'Super + L · mantém os aplicativos abertos.':'Encerra o acesso deste navegador.',btn(local?'Bloquear agora':'Encerrar acesso remoto','lock-now')),
      row('Tela, disco e suspensão','Controles independentes do bloqueio.',link('Energia','power'))),
    sample+box(select('lockWallpaper','Papel de parede','',Object.keys(backgrounds)),
      row('Desfoque','<span id="blur-level">'+Number(s.lockBlur)+' px</span>','<input aria-label="Desfoque" type="range" min="0" max="20" value="'+Number(s.lockBlur)+'" data-k="lockBlur">'),
      toggle('lockClock','Relógio',''),select('lockTime','Formato de hora','',['24 horas','12 horas']),toggle('lockDate','Data','')),
    box(toggle('lockAccount','Mostrar nome da conta','Exibe o usuário na tela bloqueada.'),row('Notificações e controles','Não exibidos enquanto a sessão estiver bloqueada.')),
    note(local?'Sessão local':'Navegador remoto')+box(row('Sessão atual','',btn(local?'Bloquear agora':'Encerrar acesso remoto','lock-now')))
  ][c.tab]
}

export const pages={power,lock}

function confirmDelay(c){
  const {s,ask,invalid,read,$}=c
  const next=minutes(s.lockDelay)
  s.lockDelay=label(s.lockPolicy.idle_minutes)
  c.render()
  if(next===s.lockPolicy.idle_minutes)return
  ask('Confirmar bloqueio por inatividade',
    c.note('Novo intervalo · '+label(next))+
    '<label>Administrador<input id="lockAdmin" autocomplete="off"></label>'+
    '<label>Senha<input id="lockPassword" type="password" autocomplete="off"></label><p id="invalid" role="alert"></p>',()=>{
    const name=read('lockAdmin')
    const password=$('#lockPassword').value
    if(!name||!password)return invalid('Preencha usuário e senha.')
    $('#lockPassword').value=''
    legacy('policy',{...s.lockPolicy,idle_minutes:next,admin_user:name,administrator:password}).then(policy=>{
      s.lockPolicy=policy
      s.lockDelay=label(policy.idle_minutes)
      parent.postMessage({type:'paje:idle-update'},location.origin)
      c.flash('Bloqueio atualizado')
    }).catch(e=>c.flash(e.message))
  },'Aplicar')
}

export async function action(c,act){
  if(act==='lock-now'){
    parent.postMessage({type:'paje:screen-cover'},location.origin)
    return
  }
  if(act!=='change')return
  if(c.el.dataset.k==='lockDelay')return confirmDelay(c)
  const {s}=c
  try{
    const updated=await c.api('/lock/appearance','PUT',{
      wallpaper:backgrounds[s.lockWallpaper],blur:Number(s.lockBlur),show_clock:s.lockClock,
      show_date:s.lockDate,hour12:s.lockTime==='12 horas',show_account:s.lockAccount
    })
    s.lockName=updated.account
    parent.postMessage({type:'paje:idle-update'},location.origin)
    c.render()
  }catch(error){
    await load(c)
    c.render()
    throw error
  }
}
