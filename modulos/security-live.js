const base='/security'
const folders={Downloads:'Downloads',Documentos:'Documents',Imagens:'Pictures',Músicas:'Music',Vídeos:'Videos'}
const state=(c,on,yes='Ativo',no='Inativo')=>c.badge(on==null?'Indisponível':on?yes:no,on?'ok':'')
function report(c,key){
  const r=c.s.secReports[key]
  return r?c.box(c.row(c.encode(r.state),'<span style="white-space:pre-wrap">'+c.encode(r.detail)+'</span>')):''
}
function history(c,firewall=false){
  const {s,box,row,btn,encode}=c
  const records=s.secEvents.map((e,i)=>({e,i})).filter(({e})=>!firewall||e.event.startsWith('firewall.'))
  return box(records.map(({e,i})=>row(encode(e.event),encode(e.at)+' · '+encode(e.detail),btn('Detalhes','event:'+i))).join('')||row('Sem eventos','Nenhum evento registrado para esta conta.'))
}
function shield(c){
  const {hero,tools,btn,box,row,badge,link,title,s}=c
  const h=s.secHost
  const count=Number(h.pf!==true)+Number(!h.clam)
  return hero('shield',count?count+' item(ns) para revisar':'Visão geral','Inventário local do FreeBSD',btn('Atualizar','refresh',true))+
    '<div class="grid">'+[
      ['wall','Firewall',state(c,h.pf)],
      ['scan','ClamAV',state(c,h.clam,'Instalado','Não instalado')],
      ['net','Acesso remoto',state(c,h.web,'Porta em escuta','Porta fechada')],
      ['lock','Bloqueio de tela',badge('Configurar')]
    ].map(([id,label,status])=>'<button class="tile" data-go="'+id+'">'+c.icon(id)+'<div class="grow"><h3>'+label+'</h3>'+status+'</div>'+c.svg('arrow')+'</button>').join('')+'</div>'+
    title('Atividade recente')+box(...s.secEvents.slice(0,2).map(e=>row(c.encode(e.event),c.encode(e.at))),row('Auditoria de segurança','',link('Ver eventos','log')))
}
function ruleTable(c,dir){
  const {s,tools,title,btn,badge,encode}=c
  const rows=Object.entries(s.secDraft.rules).filter(([,v])=>v.dir===dir)
  return tools(title(dir+' · '+rows.length),btn('+ Nova regra de '+dir.toLowerCase(),'createRule:'+dir))+
    '<section class="tablewrap"><table><thead><tr><th>Nome / descrição</th><th>Protocolo / porta</th><th>'+(dir==='Entrada'?'Origem':'Destino')+'</th><th>Ação</th><th>Opções</th></tr></thead><tbody>'+
    (rows.map(([k,v])=>'<tr><td><b>'+encode(v.name)+'</b><small>'+encode(v.desc)+'</small></td><td>'+encode(v.proto+' '+v.port)+'</td><td>'+encode(v.scope)+'</td><td>'+badge(v.enabled?v.policy:'Pausada')+'</td><td>'+btn('Editar','edit:'+k)+'</td></tr>').join('')||'<tr><td colspan="5">Sem regras nesta direção.</td></tr>')+'</tbody></table></section>'
}
function wall(c){
  const {tabs,s,tools,btn,hero,box,row,title,note,encode}=c
  const h=s.secHost
  const create=tools(btn('Adicionar serviço','createService'),btn('Criar regra','createRule:Entrada',true))
  const live=s.pf
  const pending=live?.phase==='pending'
  const labels={idle:'Sem teste em andamento',checking:'Validando',busy:'Outro administrador está testando',pending:'Aguardando confirmação',confirmed:'Revisão '+live?.version+' confirmada',reverted:'Política anterior restaurada',offline:'SSH ou desktop indisponível',external:'Configuração externa detectada. Nenhuma alteração.',failed:'O PF recusou a configuração',recovery_error:'Falha na restauração. Confira o console local.'}
  const actions=pending?tools(btn('Reverter agora','pf:rollback'),btn('Confirmar e salvar','pf:confirm',true)):live?btn('Testar e aplicar','pf:apply',true):''
  const message=box(row('Rascunho '+s.secDraft.version,live?labels[live.phase]:'Atualize o serviço do sistema para aplicar regras.',actions))+
    note(pending?'Reversão automática às '+new Date(live.expires*1000).toLocaleTimeString()+'. Verifique o acesso pelo navegador e por uma nova conexão SSH antes de confirmar.':'A primeira regra ativa correspondente vence. Os demais pacotes passam. Portas administrativas e tráfego local do computador são preservados.')
  return tabs('Estado','Serviços','Regras','Eventos')+[
    hero('wall','PF · '+(h.pf==null?'estado desconhecido':h.pf?'ativo':'desativado'),h.pf_tools?'FreeBSD · pfctl disponível':'pfctl indisponível',btn('Atualizar','refresh'))+
    box(row('Entrada e saída','Regras do computador',c.badge(h.pf?'PF ativo':'PF inativo')),row('Proteção de acesso','Portas de administração reservadas.'))+create+message,
    tools(title('Catálogo de serviços'),btn('Adicionar serviço','createService',true))+
    box(...Object.entries(s.secDraft.services).map(([k,x])=>row(encode(x.name),encode(x.proto+' '+x.port+' · '+x.desc),btn('Criar regra','createFor:'+k)))),
    create+message+ruleTable(c,'Entrada')+ruleTable(c,'Saída'),
    history(c,true)
  ][c.tab]
}
function net(c){
  const {s,note,box,row,title,link,btn}=c
  return note('O estado reflete as portas locais em escuta. A desativação está bloqueada para preservar o acesso.')+
    box(row('Desktop no navegador','HTTPS · 8445',state(c,s.secHost.web)),row('Servidor SSH','TCP · 22',state(c,s.secHost.ssh)),row('Permissões de entrada','',link('Ver serviços','wall',1)))+
    title('Autenticação')+box(row('Chaves de acesso SSH','',link('Gerenciar','key')),row('Rede local','Descoberta e compartilhamento',link('Configurar','share')))+c.tools(btn('Atualizar','refresh'))
}
function share(c){
  const {s,box,row,link}=c
  return box(row('Descoberta Bonjour','UDP · 5353',state(c,s.secHost.mdns,'Em escuta','Porta fechada')),row('Compartilhamento SMB','TCP · 445',state(c,s.secHost.files,'Em escuta','Porta fechada')),row('Regras de entrada','',link('Firewall','wall',1)))+c.note('Somente consulta. O painel não publica pastas ou ativa serviços de rede.')
}
function scan(c){
  const {s,hero,tabs,box,row,note,select,btn}=c
  return hero('scan',s.secHost.clam?'ClamAV instalado':'ClamAV indisponível',s.secHost.clam?'Verificação sob demanda · sem alteração dos arquivos':'Instalação automática indisponível',btn('Atualizar','refresh'))+
    tabs('Painel','Detecções','Quarentena','Saci','Assinaturas','Vulnerabilidades')+[
      box(select('secFolder','Pasta do Workspace','Verificação recursiva sem seguir links.',Object.keys(folders)),row('Verificação','Limite de 55 segundos.',s.secHost.clam?btn('Verificar agora','scan',true):''))+report(c,'scan'),
      report(c,'scan')||note('Nenhuma verificação registrada.'),
      note('Isolamento automático indisponível.'),
      note('Integração com o menu do Saci indisponível.'),
      note('Gerenciamento de assinaturas indisponível.'),
      box(row('Pacotes e vulnerabilidades','Usa a base local do pkg audit, sem atualização pela rede.',btn('Revisar pacotes','probe:audit',true)))+report(c,'audit')
    ][c.tab]
}
function check(c){
  const fields=[['packages','Integridade dos pacotes','Somas de verificação dos pacotes instalados via pkg.'],['disk','Saúde do armazenamento','Leitura SMART de até quatro discos compatíveis.'],['memory','Memória física','Inventário de memória física pelo FreeBSD.']]
  const [key,name,detail]=fields[c.tab]
  return c.tabs('Arquivos e pacotes','Discos','Memória')+c.hero('check',name,detail,c.btn('Verificar','probe:'+key,true))+report(c,key)
}
export const pages={shield,wall,net,share,scan,check,log:c=>history(c)}
export async function load(c){
  if(!Object.hasOwn(pages,c.current))return
  const [secHost,secDraft,secReports,secEvents]=await Promise.all(['/status','/firewall','/reports','/events'].map(p=>c.api(base+p)))
  if(c.current==='wall'){
    c.s.pf=await c.api(base+'/firewall/live').catch(()=>null)
    if(c.s.pf?.phase==='pending')monitor(c)
  }
  Object.assign(c.s,{secHost,secDraft,secReports,secEvents})
}
async function save(c,path,method,body){
  c.s.secDraft=await c.api(base+'/firewall/'+path+'?version='+c.s.secDraft.version,method,body)
  c.s.secEvents=await c.api(base+'/events')
  c.go('wall',path==='services'?1:2)
}
function editor(c,mode,key){
  const {field,ask,btn,read,invalid,$,s}=c
  const services=s.secDraft.services
  const item=s.secDraft.rules[key]
  const service=mode==='createService'
  const template=mode==='createFor'?services[key]:item
  const r={dir:'Entrada',policy:'Permitir',scope:'Rede local',enabled:true,proto:'TCP',...template}
  if(mode==='createRule')r.dir=key
  const keys=Object.keys(services)
  const preset=services[item?.service||key]
  const pick=service?'':field('preset','Serviço',preset?.name,['Personalizado',...keys.map(k=>services[k].name)])+field('dir','Direção',r.dir,['Entrada','Saída'])
  const more=service?'':field('policy','Ação',r.policy,['Permitir','Bloquear'])+field('scope','Rede local, Qualquer rede ou IP/CIDR',r.scope)+field('enabled','Estado',r.enabled?'Ativa':'Pausada',['Ativa','Pausada'])
  ask(service?'Adicionar serviço':item?'Editar regra':'Criar regra','<div class="editor">'+pick+field('name','Nome',r.name)+field('proto','Protocolo',r.proto,['TCP','UDP','TCP + UDP'])+field('port','Porta, lista ou intervalo',r.port)+more+field('desc','Descrição',r.desc)+'</div><p>Exemplos · 8080, 443,8443 ou 8000-8010</p><p role="alert" id="invalid"></p>'+(item?btn('Excluir regra','deleteRule:'+key):''),()=>{
    const data={name:read('name'),port:read('port').replaceAll(' ',''),proto:read('proto'),desc:read('desc')}
    if(!data.name||!data.port)return invalid('Informe nome e porta.')
    if(!service)Object.assign(data,{dir:read('dir'),scope:read('scope'),enabled:read('enabled')==='Ativa',policy:read('policy'),service:keys[$('#preset').selectedIndex-1]||''})
    save(c,service?'services':item?'rules/'+key:'rules',item?'PUT':'POST',data).catch(e=>c.flash(e.message))
  },service?'Adicionar serviço':'Salvar rascunho')
  if(!service)$('#preset').onchange=()=>{
    const p=services[keys[$('#preset').selectedIndex-1]]
    if(p)for(const k of ['name','proto','port','desc'])$('#'+k).value=p[k]
  }
}
function monitor(c){
  clearTimeout(c.s.pfTimer)
  c.s.pfTimer=setTimeout(async()=>{
    if(c.s.pf?.phase!=='pending')return
    try{
      const live=await c.api(base+'/firewall/live')
      if(live.phase==='pending')return monitor(c)
      await load(c)
      c.render()
    }catch(e){c.flash(e.message)}
  },2000)
}
async function applyPolicy(c,op){
  const payload=op==='apply'?{version:c.s.secDraft.version}:{token:c.s.pf.token}
  const result=await c.api(base+'/firewall/'+op,'POST',payload)
  await load(c)
  c.render()
  if(result.phase==='confirmed')c.flash('Regras gravadas para a próxima inicialização.')
}
export async function action(c,act){
  const [a,k]=act.split(':')
  switch(a){
    case 'pf':
      if(k==='apply')return c.ask('Testar regras no computador?',c.note('O rascunho substituirá todas as regras do painel durante 60 segundos. Sem confirmação, a política anterior volta automaticamente. Conexões existentes podem continuar ativas.'),()=>applyPolicy(c,k),'Iniciar teste')
      return applyPolicy(c,k)
    case 'refresh':await load(c);return c.render()
    case 'change':return c.render()
    case 'event':{
      const e=c.s.secEvents[k]
      return c.ask(c.encode(e.event),c.box(c.row(c.encode(e.at),c.encode(e.detail))),()=>{},'Fechar')
    }
    case 'createRule':case 'edit':case 'createFor':case 'createService':return editor(c,a,k)
    case 'deleteRule':return c.ask('Excluir regra?',c.note('Remover o rascunho da conta.'),()=>{save(c,'rules/'+k,'DELETE').catch(e=>c.flash(e.message))},'Excluir')
    case 'probe':case 'scan':{
      const kind=a==='scan'?'scan':k
      const result=await c.api(base+(a==='scan'?'/scan':'/integrity/'+kind),'POST',a==='scan'?{folder:folders[c.s.secFolder||'Downloads']}:undefined)
      c.s.secReports[kind]=result
      c.render()
    }
  }
}
