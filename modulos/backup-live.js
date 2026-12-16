const sets={Documents:'Documentos',Downloads:'Downloads',Pictures:'Imagens',Music:'Músicas',Projects:'Projetos'}
const names=Object.keys(sets)
const date=iso=>new Date(iso).toLocaleString('pt-BR')
const size=n=>(n/1048576).toLocaleString('pt-BR',{maximumFractionDigits:2})+' MB'
const path='Workspace / Backups'
const periods={manual:'Manual',daily:'Diariamente',weekly:'Segunda-feira',monthly:'Dia 1 de cada mês'}
const sshField='<label>Frase secreta da chave SSH<input type="password" id="backupSSH" autocomplete="off" maxlength="256"></label>'
function ssh(c){
 const input=c.$('#backupSSH')
 if(!input)return {}
 const data={ssh_password:input.value}
 input.value=''
 if(data.ssh_password.length<12)throw Error('Informe a frase secreta da chave SSH.')
 return data
}
function pass(on){
 return (on?'<label>Senha da cópia · mínimo 12 caracteres<input id="backupPassword" type="password" autocomplete="new-password" maxlength="256"></label>':'')+'<p id="invalid" role="alert"></p>'
}
function password(c,on){
 if(!on)return {}
 const field=c.$('#backupPassword')
 const result={password:field.value}
 field.value=''
 return result
}
export async function load(c){
 if(c.current!=='backup')return
 const data=await c.api('/backup')
 const servers=(await c.api('/keys')).filter(x=>x.kind==='profile')
 const plan=data.plan
 Object.assign(c.s,{servers,period:periods[plan.frequency],backupHour:plan.hour,
   backupRemote:!!plan.remote,backupProfile:plan.remote?.profile||'',
   fingerprint:plan.remote?.fingerprint||'',directory:plan.remote?.directory||'/',
   nextRun:data.next_run,backupStatus:data.status,fromRemote:false})
 c.s.copies=data.snapshots
 c.s.savedPlan=data.plan
 c.s.encrypt=data.plan.encrypted
 names.forEach(name=>c.s['bk'+name]=data.plan.folders.includes(name))
 choose(c,0)
}
function choose(c,i){
 c.s.snap=i
 c.s.fromRemote=false
 for(const folder of names)c.s['restore'+folder]=!!c.s.copies[i]?.folders.includes(folder)
}
function overview(c){
 const {s,icon,btn,box,row,badge,title,note}=c
 const last=s.copies[0]
 const banner='<div class="banner">'+icon('log')+'<div><small>Última cópia</small><h2>'+(last?date(last.created):'Nenhuma cópia')+'</h2><p>'+path+'</p></div>'+btn('Criar backup','backup',true)+'</div>'
 return banner+box(row('Próxima cópia',(s.nextRun?date(s.nextRun):'Manual')+' · '+s.savedPlan.folders.map(f=>sets[f]).join(', '),btn('Editar plano','plan')),row('Proteção',s.savedPlan.encrypted?'AES-256-GCM com senha':'ZIP sem criptografia',badge('Retenção manual'))) +
 (s.backupStatus?note(c.encode(s.backupStatus)):'')+
 note('A cópia local não protege contra falha do disco. Limite de 2 GiB e 50 mil itens. Links simbólicos e arquivos especiais são ignorados.')+
 title('Linha do tempo')+box(s.copies.map((x,i)=>row(date(x.created),x.name+(x.remote?(x.replicated?' · SFTP verificado em '+date(x.remote_checked):' · Réplica SFTP não confirmada'):'')+' · '+size(x.bytes)+' · '+x.files+' arquivos · '+x.skipped+' ignorados'+(x.checked?' · SHA-256 conferido em '+date(x.checked):''),btn('Verificar','verify:'+i)+(x.remote?btn('Verificar SFTP','checkSftp:'+i):'')+btn('Restaurar','version:'+i))).join('')||row('Sem cópias','Revise o plano antes de criar sua primeira cópia.'))
}
function plan(c){
 const {box,row,toggle,title,tools,btn,note}=c
 const {s,select,encode}=c
 const target=s.servers.length?row('Perfil SSH','Cofre da conta','<select data-k="backupProfile" aria-label="Perfil SSH"><option value="">Selecione…</option>'+
   s.servers.map(x=>'<option value="'+encode(x.id)+'" '+(s.backupProfile===x.id?'selected':'')+'>'+encode(x.metadata.user+'@'+x.name+':'+x.metadata.port+' · '+x.metadata.key)+'</option>').join('')+'</select>'):
   row('Nenhum perfil SSH','Adicione um servidor.',c.link('Chaves e credenciais','key'))
 return box(row('Destino',path),toggle('backupRemote','Servidor da rede · SFTP','Manter uma segunda cópia criptografada.'),
   ...(s.backupRemote?[target,row('Pasta no servidor','Caminho absoluto de uma pasta existente.','<input aria-label="Pasta SFTP" data-k="directory" value="'+encode(s.directory)+'">'),
   row('Impressão da chave SSH','Confirme com o administrador do servidor.','<input aria-label="Impressão SSH" data-k="fingerprint" placeholder="SHA256:…" value="'+encode(s.fingerprint)+'">')]:[]),
   select('period','Frequência','Horário do computador',Object.values(periods)),
   ...(s.period!==periods.manual?[row('Horário','','<input type="time" aria-label="Horário" data-k="backupHour" value="'+encode(s.backupHour)+'">')]:[]),
   s.backupRemote?row('Criptografia obrigatória','AES-256-GCM'):toggle('encrypt','Criptografar cópias','Sem a senha a cópia não poderá ser recuperada.'))+
 title('Incluir no backup')+box(...names.map(name=>toggle('bk'+name,sets[name],name)))+
 tools(btn('Salvar plano','savePlan',true))+note('A seleção vale para as próximas cópias. Nenhuma versão será excluída automaticamente.')
}
function restore(c){
 const {s,box,row,toggle,title,tools,btn,note}=c
 const snap=s.copies[s.snap]
 if(!snap)return note('Crie um backup antes de restaurar.')
 return box(row('Versão selecionada',date(snap.created)+' · '+snap.name,btn('Escolher outra','overview')),row('Restaurar em','Nova pasta no Workspace · originais preservados'))+
 (snap.remote?box(toggle('fromRemote','Restaurar via SFTP','Usar a réplica do servidor em vez do arquivo local.')):'')+title('Selecionar conteúdo')+box(...snap.folders.map(name=>toggle('restore'+name,sets[name],name)))+tools(btn('Revisar restauração','restore',true))
}
export const pages={backup:c=>c.tabs('Visão geral','Plano de backup','Restaurar')+[overview,plan,restore][c.tab](c)}
export async function action(c,act){
 const {s,api,go,ask,box,row,flash,note}=c
 const [op,id]=act.split(':')
 if(op==='change'){
   if(['backupRemote','period'].includes(c.el.dataset.k))c.render()
   return
 }
 if(op==='plan')return go('backup',1)
 if(op==='overview')return go('backup')
 if(op==='version'){choose(c,+id);return go('backup',2)}
 if(op==='savePlan'){
  const folders=names.filter(name=>s['bk'+name])
  if(!folders.length)return flash('Selecione pelo menos uma pasta.')
  const remote=s.backupRemote?{profile:s.backupProfile,directory:s.directory.trim(),fingerprint:s.fingerprint.trim()}:null
  if(remote&&(!remote.profile||!remote.directory.startsWith('/')||!/^SHA256:[a-zA-Z0-9+/]{43}$/.test(remote.fingerprint)))return flash('Confira o perfil, a pasta e a impressão SSH.')
  const frequency=Object.keys(periods).find(k=>periods[k]===s.period)
  const encrypted=s.encrypt||!!remote
  const unlock=encrypted&&frequency!=='manual'
  const details=unlock?'Para executar sem intervenção, o computador guardará as senhas cifradas até a alteração do plano. Guarde a senha da cópia para restaurar os arquivos.':'As senhas deste plano não serão salvas.'
  return ask('Revisar plano',box(row(s.period,folders.map(f=>sets[f]).join(', ')))+note(details)+(remote?sshField:'')+pass(unlock),async()=>{
    const body={folders,frequency,encrypted,remote,hour:s.backupHour,...password(c,unlock),...ssh(c)}
    if(unlock&&body.password.length<12)return c.invalid('Use pelo menos 12 caracteres.')
    await api('/backup/plan','PUT',body)
    await load(c)
    go('backup');flash('Plano salvo')
  },'Salvar plano')
 }
 if(op==='checkSftp'){
   const snap=s.copies[id]
   return ask('Verificar réplica SFTP',sshField,async()=>{
     s.copies[id]=await api('/backup/'+snap.name+'/remote-verify','POST',ssh(c))
     c.render();flash('Réplica verificada')
   },'Verificar')
 }
 if(op==='verify'){
  const checked=await api('/backup/'+s.copies[id].name+'/verify','POST',{})
  s.copies[id]=checked;c.render();return flash('Integridade SHA-256 confirmada')
 }
 if(op==='backup'||op==='restore'){
  const isNew=op==='backup'
  const item=isNew?s.savedPlan:s.copies[s.snap]
  const folders=isNew?item.folders:item.folders.filter(name=>s['restore'+name])
  if(!folders.length)return flash('Selecione pelo menos uma pasta.')
  const remote=item.remote&&(isNew||s.fromRemote)
  return ask(isNew?'Criar backup':'Restaurar em nova pasta',box(row(isNew?path:'Workspace / Restaurado-…',folders.map(f=>sets[f]).join(', ')))+note(isNew?remote?'A cópia será gravada no computador e no servidor.':'A cópia será gravada no mesmo disco.':'Os arquivos originais serão preservados.')+(remote?sshField:'')+pass(item.encrypted),async()=>{
   try{
    const data={...password(c,item.encrypted),...ssh(c)}
    if(item.encrypted&&data.password.length<12)return c.invalid('Use pelo menos 12 caracteres.')
    const result=isNew?await api('/backup','POST',data):await api('/backup/'+item.name+'/restore','POST',{...data,folders,remote:!!remote})
    await load(c)
    go('backup');flash(isNew?result.remote?(result.replicated?'Cópias local e SFTP verificadas.':'Cópia local salva. A réplica SFTP falhou.'):'Cópia criada em '+path:'Restaurado em Workspace / '+result.folder)
   }catch(e){return c.invalid(e.message)}
  },isNew?'Criar cópia':'Restaurar')
 }
}
