'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const panelItems=[
 ['security-center','security','⬡','Central de segurança','Security center','Centro de seguridad'],
 ['remote-access','security','▣','Acesso remoto','Remote access','Acceso remoto'],
 ['firewall','security','▤','Firewall','Firewall','Cortafuegos'],
 ['antivirus','security','✧','Proteção contra ameaças','Threat protection','Protección contra amenazas'],
 ['integrity','security','✓','Integridade do sistema','System integrity','Integridad del sistema'],
 ['audit','security','☷','Auditoria de segurança','Security audit','Auditoría de seguridad'],
 ['sharing','network','⇄','Descoberta e compartilhamento','Discovery and sharing','Detección y uso compartido'],
 ['darknode','deepweb','◈','DarkNode','DarkNode','DarkNode']
];
window.SettingsPreviewCatalog.unshift(...panelItems.map(([id,group,icon,pt,en,es])=>({id,group,icon,title:{pt,en,es},description:'Tribo OS',items:[]})));
const catalog=window.SettingsPreviewCatalog, byId=new Map(catalog.map(m=>[m.id,m]));
const groups={
 input:['Entrada e saída','Input & output','Entrada y salida'],devices:['Dispositivos conectados','Connected devices','Dispositivos conectados'],network:['Rede','Network','Red'],appearance:['Aparência e estilo','Appearance & style','Apariencia y estilo'],apps:['Aplicativos e janelas','Apps & windows','Aplicaciones y ventanas'],deepweb:["Deep Web","Deep Web","Deep Web"],security:['Segurança e privacidade','Security & privacy','Seguridad y privacidad'],locale:['Idioma e horário','Language & time','Idioma y horario'],system:['Sistema','System','Sistema']
};
const words={
users:['Usuários e sessões','Users & sessions','Usuarios y sesiones'],title:['Configurações do Sistema','System settings','Configuración del sistema'],preview:['Prévia de arquitetura','Architecture preview','Vista de arquitectura'],offline:['Prévia local · nenhuma alteração real','Local preview · no real changes','Vista local · sin cambios reales'],quick:['Configurações rápidas','Quick settings','Configuración rápida'],search:['Buscar configurações','Search settings','Buscar configuración'],planned:['Escopo proposto','Proposed scope','Alcance propuesto'],modules:['módulos independentes','independent modules','módulos independientes'],intro:['Escolha uma categoria para conhecer as configurações propostas. Cada módulo será desenvolvido e validado separadamente.','Choose a category to review the proposed settings. Each module will be developed and validated separately.','Elige una categoría para revisar la configuración propuesta. Cada módulo se desarrollará y validará por separado.'],features:['Configurações previstas','Planned settings','Configuración prevista'],boundary:['Integração futura','Future integration','Integración futura'],boundaryDesc:['Este módulo é apenas um escopo editorial. Antes de implementá-lo, serão verificadas as capacidades reais do FreeBSD e as configurações existentes do Tribo.','This module is a planning outline. FreeBSD capabilities and existing Tribo settings will be verified before implementation.','Este módulo es una propuesta. Se verificarán las capacidades de FreeBSD y la configuración de Tribo antes de implementarlo.'],review:['Ver prévia aprovada','Open approved preview','Ver vista aprobada'],create:['Adicionar usuário','Add user','Añadir usuario'],localAccounts:['Contas locais (exemplo)','Local accounts (example)','Cuentas locales (ejemplo)'],admin:['Administrador','Administrator','Administrador'],standard:['Padrão','Standard','Estándar'],edit:['Editar','Edit','Editar'],login:['Inicialização e acesso','Startup & access','Inicio y acceso'],autologin:['Login automático','Automatic login','Inicio automático'],num:['Num Lock na inicialização','Num Lock at startup','Num Lock al iniciar'],idle:['Bloqueio por ociosidade','Idle lock','Bloqueo por inactividad'],on:['Ativado','Enabled','Activado'],newUser:['Nova conta local','New local account','Nueva cuenta local'],userIntro:['Configure a identidade, os grupos e o ambiente do novo usuário. Nenhuma conta real será criada nesta prévia.','Configure identity, groups and environment. No real account will be created in this preview.','Configura identidad, grupos y entorno. No se creará ninguna cuenta real en esta vista.'],identity:['Identificação','Identity','Identificación'],fullname:['Nome completo','Full name','Nombre completo'],username:['Nome de usuário','Username','Usuario'],avatar:['Avatar','Avatar','Avatar'],password:['Senha fictícia','Demo password','Contraseña ficticia'],confirm:['Confirmar senha fictícia','Confirm demo password','Confirmar contraseña ficticia'],type:['Tipo de conta','Account type','Tipo de cuenta'],groups:['Grupos de acesso','Access groups','Grupos de acceso'],groupsIntro:['Exemplos para revisão. A implementação consultará os grupos existentes no FreeBSD; nenhum grupo será criado ou atribuído automaticamente.','Review examples. Implementation will query existing FreeBSD groups; none will be created or assigned automatically.','Ejemplos para revisión. La implementación consultará los grupos de FreeBSD; ninguno se creará o asignará automáticamente.'],environment:['Ambiente e sessão','Environment & session','Entorno y sesión'],uid:['UID (automático por padrão)','UID (automatic by default)','UID (automático por defecto)'],shell:['Shell','Shell','Shell'],home:['Diretório pessoal','Home directory','Directorio personal'],cancel:['Cancelar','Cancel','Cancelar'],save:['Salvar prévia','Save preview','Guardar vista'],saved:['Conta fictícia registrada somente nesta prévia.','Demo account recorded only in this preview.','Cuenta ficticia registrada solo en esta vista.'],noResults:['Nenhum resultado encontrado.','No results found.','No se encontraron resultados.'],optional:['Dependente do serviço instalado','Depends on installed service','Depende del servicio instalado'],elevated:['Acesso privilegiado — exige revisão','Elevated access — review required','Acceso privilegiado — requiere revisión'],permission:['Permissões dependem da conta, dos dispositivos e dos serviços disponíveis.','Permissions depend on the account, devices and available services.','Los permisos dependen de la cuenta y servicios disponibles.'],passwordError:['As senhas fictícias não coincidem.','Demo passwords do not match.','Las contraseñas ficticias no coinciden.'],noPassword:['Use apenas dados fictícios.','Use demo data only.','Usa solo datos ficticios.'],moduleText:['Descrição técnica em português para validação editorial.','Technical outline in Portuguese for editorial review.','Descripción técnica en portugués para revisión editorial.']};
let locale='pt',current='quick',history=[],pendingScan='';
const index=()=>({pt:0,en:1,es:2})[locale]??0, t=k=>words[k]?.[index()]??k, group=k=>groups[k]?.[index()]??k, title=m=>m.title[locale]||m.title.pt;
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const badge=()=>current==='quick'?'':'<span class="badge">'+esc(t('planned'))+'</span>';
function head(groupName,name,desc){return '<div class="page-head"><div><div class="eyebrow">'+esc(groupName)+'</div><h1>'+esc(name)+'</h1><p>'+esc(desc)+'</p></div>'+badge()+'</div>'}
const groupIcons={input:'⌨',devices:'◈',network:'◎',appearance:'◐',apps:'▣',deepweb:'◈',security:'⬡',locale:'◷',system:'⚙'};
let openGroup=null;
function renderNav(){
 const query=$('#search').value.trim().toLowerCase(),nav=$('#categories'),scroll=nav.scrollTop;
 nav.replaceChildren();
 function add(parent,id,label,icon){
  const b=document.createElement('button');b.className='nav-item';b.dataset.route=id;
  b.setAttribute('aria-current',current===id||(current==='create-user'&&id==='users')?'page':'false');
  b.innerHTML='<span class="nav-icon">'+esc(icon)+'</span><span>'+esc(label)+'</span>';
  b.onclick=()=>navigate(id);parent.append(b)
 }
 if(!query)add(nav,'quick',t('quick'),'✦');
 for(const key of Object.keys(groups)){
  const items=catalog.filter(m=>m.group===key&&(!query||[...Object.values(m.title),m.description,...m.items,group(key)].join(' ').toLowerCase().includes(query)));
  if(!items.length)continue;
  const section=document.createElement('section');section.className='nav-section';
  const expanded=Boolean(query)||openGroup===key;
  const header=document.createElement('button');header.className='group-toggle';
  header.setAttribute('aria-expanded',String(expanded));header.setAttribute('aria-controls','category-'+key);
  header.innerHTML='<span class="nav-icon">'+esc(groupIcons[key])+'</span><span class="group-name">'+esc(group(key))+'</span><span class="group-count">'+items.length+'</span><span class="group-chevron" aria-hidden="true">›</span>';
  header.onclick=()=>{if(query)return;openGroup=openGroup===key?null:key;renderNav()};
  section.append(header);
  const body=document.createElement('div');body.className='group-items';body.id='category-'+key;body.hidden=!expanded;
  items.forEach(m=>add(body,m.id,title(m),m.icon));section.append(body);nav.append(section)
 }
 if(!nav.children.length)nav.textContent=t('noResults');
 nav.scrollTop=query?0:Math.min(scroll,nav.scrollHeight-nav.clientHeight);
}
function quick(){
  return '<header class="section-heading"><h1>'+esc(t('quick'))+'</h1></header><div class="tiles">'+
    ['users','energy','lock','display','dock','region','storage','network','backup'].map(id=>{
      const m=byId.get(id);
      return '<button class="tile" data-route="'+id+'"><span class="nav-icon">'+esc(m.icon)+'</span><strong>'+esc(title(m))+'</strong></button>';
    }).join('')+'</div>';
}
function moduleBody(m){return head(group(m.group),title(m),m.description)+(locale==='pt'?'':'<p class="description">'+esc(t('moduleText'))+'</p>')+'<div class="panel"><h2>'+esc(t('features'))+'</h2>'+m.items.map((v,i)=>'<div class="module-row"><span class="number">0'+(i+1)+'</span><div><strong>'+esc(v)+'</strong></div></div>').join('')+'</div><div class="callout"><strong>'+esc(t('boundary'))+'</strong><br>'+esc(t('boundaryDesc'))+'</div>'}
function navigate(id){if(id!=='quick'&&id!=='create-user'&&!byId.has(id))return;showNavigation(false);if(id!==current){history.push(current);current=id;}openGroup=id==='quick'?null:byId.get(id==='create-user'?'users':id)?.group;render();window.location.hash=current}
function language(lang){locale=lang;document.documentElement.lang=lang==='pt'?'pt-BR':lang==='en'?'en-US':'es-ES';$$('[data-i]').forEach(x=>x.textContent=t(x.dataset.i));$('#search').placeholder=t('search');$('#search').setAttribute('aria-label',t('search'));render()}
$('#back').onclick=()=>{if(history.length){current=history.pop();openGroup=current==='quick'?null:byId.get(current==='create-user'?'users':current)?.group;render();window.location.hash=current}};
$('#search').oninput=renderNav;
const container=$('.settings-app'),navToggle=$('#nav-toggle');
function showNavigation(open){
  container.classList.toggle('show-nav',open);
  navToggle.setAttribute('aria-expanded',String(open));
}
navToggle.onclick=()=>showNavigation(!container.classList.contains('show-nav'));
Object.assign(words,{
  intro:['Escolha uma configuração.','Choose a setting.','Elige una configuración.'],
  preview:['Tribo OS','Tribo OS','Tribo OS'],offline:['FreeBSD','FreeBSD','FreeBSD'],
  password:['Senha da nova conta','New account password','Contraseña de la cuenta nueva'],
  verify:['Senha do administrador','Administrator password','Contraseña del administrador'],
  save:['Salvar','Save','Guardar'], displayTime:['Apagar a tela (minutos)','Turn display off (minutes)','Apagar la pantalla (minutos)'],
  minutes:['Minutos (0 desativa)','Minutes (0 disables)','Minutos (0 desactiva)'],
  failed:['Falha ao consultar ou salvar','Unable to load or save','Error al consultar o guardar'],
  saved:['Alterações salvas','Changes saved','Cambios guardados'],
  supply:['Alimentação externa','External power','Alimentación externa'],
  battery:['Bateria','Battery','Batería'],unknown:['Indisponível','Unavailable','No disponible'],
  selectGroups:['Grupos disponíveis neste computador','Groups on this computer','Grupos disponibles en este equipo']
});
let generation=0;
async function api(path,method='GET',body){
  const response=await fetch('/api/settings/'+path,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(!response.ok)throw Error(response.status+' '+((await response.json()).detail||''));
  return response.json();
}
function field(label,name,type='text',attrs=''){
  return '<label class="paje-label">'+esc(label)+'<input class="paje-input" name="'+name+'" type="'+type+'" '+attrs+'></label>';
}
function submitRow(){
  return field(t('admin'),'admin_user','text','required autocomplete="username"')+field(t('verify'),'administrator','password','required autocomplete="current-password"')+
    '<button type="submit" class="paje-btn paje-btn-primary">'+esc(t('save'))+'</button><output role="status"></output>';
}
function setWorkspaceLoading(on){
  const ws=document.querySelector('.workspace');
  if(!ws)return;
  let ov=ws.querySelector(':scope > .tribo-loading-overlay');
  if(!ov){
    ov=document.createElement('div');
    ov.className='tribo-loading-overlay';
    ov.setAttribute('aria-live','polite');
    ov.innerHTML='<span class="tribo-loading-spinner"></span><span>'+esc(['Carregando…','Loading…','Cargando…'][index()])+'</span>';
    ws.appendChild(ov);
  }
  ov.hidden=!on;
}
async function render(){
  const version=++generation, id=current, content=$('#content'), module=byId.get(id);
  const switched=content.dataset.routeId!==id;
  if(switched){
    content.dataset.routeId=id;
    content.scrollTo(0,0);
    setWorkspaceLoading(true);
  }
  const doneLoading=()=>{ if(version===generation) requestAnimationFrame(()=>setWorkspaceLoading(false)); };
  renderNav();
  $('#back').disabled=!history.length;
  navToggle.setAttribute('aria-label',t('title'));
  $('#breadcrumb').textContent=module?title(module):t(id==='quick'?'quick':'newUser');
  if(!['desktop','windows','notifications','defaults','sound','fonts','themes','network','mouse','keyboard','quick','create-user','display','dock','wallpaper'].includes(id)){
    try{
      const panel=await import('./modulos/panel.js?v=033');
      if(version!==generation)return;
      if(panel.supports(id) && await panel.available()){
        if(version===generation){
          const scanPath=id==='antivirus'?pendingScan:'';
          await panel.mount(content,id,navigate,()=>current,scanPath);
          if(version===generation&&scanPath===pendingScan)pendingScan='';
        }
        doneLoading();
        return;
      }
    }catch(error){if(version===generation)content.textContent=error.message;doneLoading();return}
  }
  if(['desktop','windows' ,'notifications','defaults','about','sound','fonts','themes','network','mouse','keyboard','datetime'].includes(id)){
    try{
      const page=await import(['desktop','windows','notifications','defaults','about','sound','fonts','themes'].includes(id)?'./modulos/'+id+'-panel.js':'./modulos/controls.js');
      if(version!==generation)return;
      const root=document.createElement('section');
      content.replaceChildren(root);
      await page.mount(root,{id,locale,title:title(module),esc});
    }catch(error){
      if(version!==generation)return
      if(id==='themes' && (error instanceof TypeError || ['HTTP 403','HTTP 404'].includes(error.message))){
        content.innerHTML='<header class="section-heading"><h1 id="desktop-section-title">'+esc(title(module))+'</h1></header><div id="desktop-control" data-section="themes"></div><p></p>'
        content.querySelector('p').textContent=['Atualize o Tribo e reinicie a sessão para editar cores, ícones e ponteiros.','Update Tribo and restart your session to edit colors, icons and pointers.','Actualiza Tribo y reinicia la sesión para editar colores, iconos y punteros.'][index()]
        parent.postMessage({type:'paje:settings-controls',section:id},location.origin)
        doneLoading();
        return
      }
      content.textContent=t('failed')+' · '+error.message;
    }
    doneLoading();
    return;
  }
  if(id==='display'){
    const panel=document.createElement('tribo-monitor');
    content.innerHTML='<header class="section-heading"><h1>'+esc(title(module))+'</h1></header>';
    content.append(panel);
    await import('/app/paje/js/components/TriboMonitor.js');
    if(version===generation)await panel.refresh();
    doneLoading();
    return;
  }
  if(!['users','create-user','lock','energy'].includes(id)){
    content.innerHTML=id==='quick'?quick():moduleBody(module);
    if(['region','dock','wallpaper'].includes(id)){
      content.innerHTML='<header class="section-heading"><h1 id="desktop-section-title">'+esc(title(module))+'</h1></header><div id="desktop-control" data-section="'+id+'"></div>';
      const host=$('#desktop-control');
      host.textContent=['Abra pelo desktop Tribo atualizado','Open from the updated Tribo desktop','Abra desde el escritorio Tribo actualizado'][index()];
      parent.postMessage({type:'paje:settings-controls',section:id},location.origin);
      setTimeout(doneLoading, 160);
    } else {
      doneLoading();
    }
    return;
  }
  content.textContent='…';
  try{
    const policy=await api('policy');
    const data=['users','create-user'].includes(id)?await api('accounts'):id==='energy'?await api('energy'):null;
    if(version!==generation)return;
    const heading='<header class="section-heading"><h1>'+esc(module?title(module):t('newUser'))+'</h1>'+
      (id==='users'?'<button class="paje-btn paje-btn-secondary paje-btn-sm" data-route="create-user">+ '+esc(t('create'))+'</button>':'')+'</header>';
    if(id==='create-user'){
      content.innerHTML=heading+'<form class="form-page"><section class="panel"><h2>'+esc(t('identity'))+'</h2><div class="fields">'+
        field(t('fullname'),'name','text','required maxlength="100"')+
        field(t('username'),'user','text','required pattern="[a-z][a-z0-9_\\-]{0,30}"')+
        field(t('password'),'password','password','required minlength="8" autocomplete="new-password"')+
        '</div></section><section class="panel"><h2>'+esc(t('selectGroups'))+'</h2><div class="access-groups">'+
        data.groups.map(g=>'<label><input type="checkbox" name="groups" value="'+esc(g)+'"> '+esc(g)+'</label>').join('')+
        '</div></section><section class="panel auth-fields">'+submitRow()+'</section></form>';
      const form=content.querySelector('form');
      let manual=false;
      form.elements.user.oninput=()=>{manual=true};
      form.elements.name.oninput=()=>{if(!manual)form.elements.user.value=form.elements.name.value.trim().split(/\s+/)[0].normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9_-]/g,'')};
    }else{
      const isUsers=id==='users';
      const accountPanel=isUsers?'<section class="panel"><h2>'+esc(['Contas locais','Local accounts','Cuentas locales'][index()])+'</h2>'+
        data.users.map(a=>{
          const parts=(a.name||a.user).trim().split(/\s+/);
          const initials=parts[0][0]+(parts.length>1?parts.at(-1)[0]:'');
          return '<div class="account-row"><span class="avatar" aria-hidden="true">'+esc(initials)+'</span><div><strong>'+esc(a.name||a.user)+'</strong><small>'+esc(a.user)+' · '+esc(t(a.admin?'admin':'standard'))+'</small></div></div>';
        }).join('')+'</section>':'';
      const keys=isUsers?['autologin','autologin_user','numlock']:id==='energy'?[]:['idle_minutes'];
      const rows=keys.map(k=>{
        if(k==='autologin_user')return '<label class="setting-row"><span>'+esc(['Conta de entrada automática','Automatic sign-in account','Cuenta de inicio automático'][index()])+'</span><select class="paje-input" style="max-width:60%;min-width:0" name="autologin_user" '+(policy.autologin?'':'disabled')+'>'+data.users.map(a=>'<option value="'+esc(a.user)+'" '+(policy[k]===a.user?'selected':'')+'>'+esc((a.name||a.user)+' (@'+a.user+')')+'</option>').join('')+'</select></label>';
        const label=t(({autologin:'autologin',numlock:'num',display_minutes:'displayTime',idle_minutes:'idle'})[k]);
        if(typeof policy[k]==='boolean')return '<label class="setting-row"><span>'+esc(label)+'</span><input class="toggle" role="switch" type="checkbox" name="'+k+'" '+(policy[k]?'checked':'')+'></label>';
        return '<label class="setting-row"><span>'+esc(label)+'<small>'+esc(t('minutes'))+'</small></span><input class="paje-input minutes" type="number" required min="0" max="'+(k==='idle_minutes'?60:240)+'" name="'+k+'" value="'+Number(policy[k])+'"></label>';
      }).join('');
      let extra='';
      if(id==='energy')extra='<div class="setting-row"><span>'+esc(t('battery'))+'</span><small>'+esc(data.battery==null||Number(data.battery)<0?t('unknown'):data.battery+'%')+'</small></div>';
      if(id==='lock')extra='<button type="button" class="paje-btn paje-btn-secondary paje-btn-sm" id="lock-now">'+esc(['Bloquear agora','Lock now','Bloquear ahora'][index()])+'</button>';
      content.innerHTML=heading+'<div class="'+(isUsers?'user-grid':'preference-column')+'">'+accountPanel+
        '<form class="panel preference-form"><h2>'+esc(isUsers?t('login'):title(module))+'</h2>'+rows+extra+
        '<fieldset class="auth-fields" hidden disabled>'+submitRow()+'</fieldset></form></div>';
      const form=content.querySelector('form'),auth=form.querySelector('fieldset');
      form.oninput=()=>{
        if(isUsers)form.elements.autologin_user.disabled=!form.elements.autologin.checked;
        const changed=keys.some(k=>{const input=form.elements[k];return (input.type==='checkbox'?input.checked:input.tagName==='SELECT'?input.value:Number(input.value))!==policy[k]});
        auth.disabled=!changed;auth.hidden=!changed;
        if(!changed)form.elements.administrator.value='';
      };
    }
    const lockButton=$('#lock-now');
    if(lockButton)lockButton.onclick=()=>parent.postMessage({type:'paje:screen-cover'},location.origin);
    const form=content.querySelector('form');
    form.onsubmit=async event=>{
      event.preventDefault();const button=form.querySelector('button[type=submit]'),status=form.querySelector('output'),values=new FormData(form);
      button.disabled=true;
      try{
        if(id==='create-user'){
          await api('accounts','POST',{...Object.fromEntries(values),groups:values.getAll('groups')});navigate('users');
        }else{
          const next={...policy};
          for(const key of Object.keys(policy)){
            const input=form.elements[key];if(input)next[key]=input.type==='checkbox'?input.checked:input.tagName==='SELECT'?input.value:Number(input.value);
          }
          await api('policy','PUT',{...next,admin_user:values.get('admin_user'),administrator:values.get('administrator')});
          Object.assign(policy,next);
          parent.postMessage({type:'paje:idle-update'},location.origin);
          form.oninput();
          let result=form.querySelector('.saved-status');
          if(!result){result=document.createElement('small');result.className='saved-status';result.setAttribute('role','status');form.append(result)}
          result.textContent=t('saved');
        }
      }catch(error){status.textContent=t('failed')+' · '+error.message}
      finally{form.elements.administrator.value='';button.disabled=false}
    };
  }catch(error){if(version===generation)content.textContent=t('failed')+' · '+error.message}
  finally{doneLoading()}
}
$('#content').onclick=event=>{const button=event.target.closest('[data-route]');if(button)navigate(button.dataset.route)};

window.addEventListener('message',event=>{
  if(event.source!==parent||event.origin!==location.origin)return;
  if(event.data.type==='tribo:scan' && typeof event.data.path==='string'){
    pendingScan=event.data.path;
    return navigate('antivirus');
  }
  if(event.data.type==='tribo:section' && byId.has(event.data.section))return navigate(event.data.section);
  if(event.data.type==='paje:tema')document.documentElement.dataset.theme=event.data.theme;
  const lang=(event.data.locale||event.data.lang||'').slice(0,2);
  if(['pt','en','es'].includes(lang)&&locale!==lang)language(lang);
});
const start=location.hash.slice(1);
if(byId.has(start)){current=start;openGroup=byId.get(start).group}
language('pt');
fetch('/api/settings/panel/locale/preferences',{cache:'no-store'}).then(async response=>{
  if(!response.ok)return;
  const lang=(await response.json()).language?.slice(0,2);
  if(['pt','en','es'].includes(lang)&&lang!==locale)language(lang);
}).catch(()=>{});
parent.postMessage({type:'paje:locale-request'},location.origin);

parent.postMessage({type:'paje:settings-controls',section:'ready'},location.origin);
