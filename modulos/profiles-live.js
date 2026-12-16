const local=()=>location.origin==='http://127.0.0.1:8000'
async function policy(body){
  const res=await fetch('/api/settings/policy',{
    cache:'no-store',
    ...(body?{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  })
  if(!res.ok)throw Error(res.status===429?'Aguarde para tentar novamente.':'Não foi possível acessar a política da sessão. Confira a autenticação local.')
  return res.json()
}

export async function load(c){
  const {s,api}=c
  if(c.current==='users'){
    const [profiles,login]=await Promise.all([api('/profiles/accounts'),policy()])
    Object.assign(s,{profiles,login,profileNum:login.numlock})
  }else if(c.current==='startup'){
    s.bootApps=await api('/profiles/startup')
  }
}

function users(c){
  const {s,btn,badge,row,toggle,link,box,title,svg,encode,note}=c
  const {profiles,login}=s
  return (local()?row('Contas locais','Apenas uma conta pode iniciar a sessão automaticamente.',btn('Nova conta','profile:create',true)):
    note('As mudanças de conta exigem confirmação no computador local.'))+
    profiles.users.map(({name,user,admin},i)=>{
      const label=encode(name||user), guest=user==='visitante', active=login.autologin&&login.autologin_user===user
      const role=guest?'Visitante':admin?'Administrador':'Padrão'
      const expanded=s.profileOpen===i
      const controls=guest?row('Sessão restrita','Acesso à internet e à rede local. Login manual.'):
        row('Tipo de conta',encode(user),local()&&profiles.current!==user?
          btn(admin?'Tornar padrão':'Tornar administrador','profile:role:'+i):badge(role))+
        row('Login automático',active?'Ativo para '+label:'Solicitar senha ao entrar',local()?btn(active?'Desativar':'Ativar para '+label,'profile:login:'+i):'')
      return '<section><button class="appRow" aria-expanded="'+expanded+'" data-act="profile:show:'+i+'"><span class="avatar">'+encode((name||user)[0])+'</span><b>'+label+'</b>'+badge(role)+(active?badge('Login automático','ok'):'')+svg('arrow')+'</button>'+
        (expanded?'<div class="caps">'+controls+'</div>':'')+'</section>'
    }).join('')+
    title('Preferências da sessão')+box(local()?toggle('profileNum','Num Lock ao entrar',''):row('Num Lock ao entrar','',badge(login.numlock?'Ativado':'Desativado')),row('Aplicativos que abrem ao entrar','',link('Inicialização automática','startup')))
}

function startup({s,hero,btn,row,box,note,encode}){
  const {items,apps}=s.bootApps
  return hero('apps','Ao entrar na sessão',items.filter(a=>a.active&&apps[a.id]).length+' de '+items.length+' aplicativos ativos',btn('Adicionar aplicativo','startup:add',true))+
    box(items.map(({id,delay,active},i)=>row(encode(apps[id]||id),!apps[id]?'Desinstalado':delay?'Após '+delay+' segundos':'Imediatamente',
      (apps[id]?btn(active?'Desativar':'Ativar','startup:enable:'+i)+btn('Editar','startup:edit:'+i):'')+btn('Remover','startup:remove:'+i))).join('')||row('Nenhum aplicativo selecionado',''))+
    note('A lista é independente do login automático e da restauração das janelas.')
}
export const pages={users,startup}

function authorize(c,action,account){
  const {s,ask,field,read,$,invalid,flash}=c
  const changes=action==='login'?{autologin_user:account.user,autologin:!(s.login.autologin&&s.login.autologin_user===account.user)}:
    {numlock:!s.login.numlock}
  const prompt=action==='role'?(account.admin?'Tornar padrão':'Tornar administrador')+' · '+c.encode(account.user):
    action==='login'?(changes.autologin?'Ativar':'Desativar')+' login automático · '+c.encode(account.user):
    (changes.numlock?'Ativar':'Desativar')+' Num Lock'
  s.profileNum=s.login.numlock
  c.render()
  ask(prompt,field('profileAdmin','Administrador',s.profiles.current)+
    '<label>Senha<input id="profileSecret" type="password" autocomplete="current-password" maxlength="128"></label><p id="invalid"></p>',()=>{
    const auth={admin_user:read('profileAdmin'),administrator:$('#profileSecret').value}
    if(!auth.admin_user||!auth.administrator)return invalid('Preencha usuário e senha.')
    $('#profileSecret').value=''
    const update=action==='role'?c.api('/profiles/role','PUT',{...auth,target:account.user,admin:!account.admin}):
      policy().then(current=>policy({...current,...changes,...auth}))
    update.then(async()=>{
      if(c.current==='users'){await load(c);c.render()}
      flash('Configuração salva para a próxima sessão.')
    }).catch(e=>flash(e.message))
  },'Aplicar')
}

async function save(c,items){
  c.s.bootApps=await c.api('/profiles/startup','PUT',{items})
  c.render()
  c.flash('Inicialização automática atualizada.')
}

function edit(c,index){
  const {items,apps}=c.s.bootApps
  const item=items[index]
  const choices=Object.entries(apps).filter(([id])=>!items.some(a=>a.id===id&&a!==item))
    .sort((a,b)=>a[1].localeCompare(b[1]))
  if(!choices.length)return c.flash('Todos os aplicativos instalados já estão na lista.')
  c.ask(item?'Editar inicialização':'Adicionar aplicativo','<label>Aplicativo<select id="launchApp">'+
    choices.map(([id,name])=>'<option value="'+c.encode(id)+'" '+(id===item?.id?'selected':'')+'>'+c.encode(name)+'</option>').join('')+
    '</select></label><label>Atraso em segundos<input id="launchDelay" type="number" min="0" max="600" value="'+(item?.delay||0)+'"></label><p id="invalid"></p>',()=>{
    const delay=c.$('#launchDelay').valueAsNumber
    if(!Number.isInteger(delay)||delay<0||delay>600)return c.invalid('Informe de 0 a 600 segundos.')
    const next=[...items]
    next[item?index:items.length]={id:c.read('launchApp'),delay,active:item?.active??true}
    save(c,next).catch(e=>c.flash(e.message))
  },'Salvar')
}

export async function action(c,act){
  const [scope,key,index]=act.split(':')
  if(act==='change'&&c.el.dataset.k==='profileNum')return authorize(c,'numlock')
  if(scope==='profile'){
    if(key==='create')return c.navigate('create-user')
    if(key==='show'){
      c.s.profileOpen=c.s.profileOpen===Number(index)?null:Number(index)
      return c.render()
    }
    return authorize(c,key,c.s.profiles.users[index])
  }
  if(scope!=='startup')return
  const items=[...c.s.bootApps.items]
  if(key==='enable'){
    items[index]={...items[index],active:!items[index].active}
    return save(c,items)
  }
  if(key==='remove')return save(c,items.filter((_,i)=>i!==Number(index)))
  return edit(c,index)
}
