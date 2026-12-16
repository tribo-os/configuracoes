const sets={Documents:'Documentos',Downloads:'Downloads',Pictures:'Imagens',Music:'Músicas',Projects:'Projetos'}
const names=Object.keys(sets)
const date=iso=>new Date(iso).toLocaleString('pt-BR')
const size=n=>(n/1048576).toLocaleString('pt-BR',{maximumFractionDigits:2})+' MB'
const path='Workspace / Backups'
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
 c.s.copies=data.snapshots
 c.s.savedPlan=data.plan
 c.s.encrypt=data.plan.encrypted
 names.forEach(name=>c.s['bk'+name]=data.plan.folders.includes(name))
 choose(c,0)
}
function choose(c,i){
 c.s.snap=i
 for(const folder of names)c.s['restore'+folder]=!!c.s.copies[i]?.folders.includes(folder)
}
function overview(c){
 const {s,icon,btn,box,row,badge,title,note}=c
 const last=s.copies[0]
 const banner='<div class="banner">'+icon('log')+'<div><small>Última cópia</small><h2>'+(last?date(last.created):'Nenhuma cópia')+'</h2><p>'+path+'</p></div>'+btn('Criar backup','backup',true)+'</div>'
 return banner+box(row('Próxima cópia','Manual · '+s.savedPlan.folders.map(f=>sets[f]).join(', '),btn('Editar plano','plan')),row('Proteção',s.savedPlan.encrypted?'AES-256-GCM com senha':'ZIP sem criptografia',badge('Retenção manual'))) +
 note('A cópia local não protege contra falha do disco. Limite de 2 GiB e 50 mil itens. Links simbólicos e arquivos especiais são ignorados.')+
 title('Linha do tempo')+box(s.copies.map((x,i)=>row(date(x.created),x.name+' · '+size(x.bytes)+' · '+x.files+' arquivos · '+x.skipped+' ignorados'+(x.checked?' · SHA-256 conferido em '+date(x.checked):''),btn('Verificar','verify:'+i)+btn('Restaurar','version:'+i))).join('')||row('Sem cópias','Revise o plano antes de criar sua primeira cópia.'))
}
function plan(c){
 const {box,row,toggle,title,tools,btn,note}=c
 return box(row('Destino',path),row('Agendamento','Somente manual neste computador'),toggle('encrypt','Criptografar cópias','Sem a senha a cópia não poderá ser recuperada.'))+
 title('Incluir no backup')+box(...names.map(name=>toggle('bk'+name,sets[name],name)))+
 tools(btn('Salvar plano','savePlan',true))+note('A seleção vale para as próximas cópias. Nenhuma versão será excluída automaticamente.')
}
function restore(c){
 const {s,box,row,toggle,title,tools,btn,note}=c
 const snap=s.copies[s.snap]
 if(!snap)return note('Crie um backup antes de restaurar.')
 return box(row('Versão selecionada',date(snap.created)+' · '+snap.name,btn('Escolher outra','overview')),row('Restaurar em','Nova pasta no Workspace · originais preservados'))+
 title('Selecionar conteúdo')+box(...snap.folders.map(name=>toggle('restore'+name,sets[name],name)))+tools(btn('Revisar restauração','restore',true))
}
export const pages={backup:c=>c.tabs('Visão geral','Plano de backup','Restaurar')+[overview,plan,restore][c.tab](c)}
export async function action(c,act){
 const {s,api,go,ask,box,row,flash,note}=c
 const [op,id]=act.split(':')
 if(op==='change')return
 if(op==='plan')return go('backup',1)
 if(op==='overview')return go('backup')
 if(op==='version'){choose(c,+id);return go('backup',2)}
 if(op==='savePlan'){
  const folders=names.filter(name=>s['bk'+name])
  if(!folders.length)return flash('Selecione pelo menos uma pasta.')
  s.savedPlan=await api('/backup/plan','PUT',{folders,encrypted:s.encrypt})
  go('backup');return flash('Plano salvo')
 }
 if(op==='verify'){
  const checked=await api('/backup/'+s.copies[id].name+'/verify','POST',{})
  s.copies[id]=checked;return flash('Integridade SHA-256 confirmada')
 }
 if(op==='backup'||op==='restore'){
  const isNew=op==='backup'
  const item=isNew?s.savedPlan:s.copies[s.snap]
  const folders=isNew?item.folders:item.folders.filter(name=>s['restore'+name])
  if(!folders.length)return flash('Selecione pelo menos uma pasta.')
  return ask(isNew?'Criar backup':'Restaurar em nova pasta',box(row(isNew?path:'Workspace / Restaurado-…',folders.map(f=>sets[f]).join(', ')))+note(isNew?'A cópia será gravada no mesmo disco.':'Os arquivos originais serão preservados.')+pass(item.encrypted),async()=>{
   try{
    const data=password(c,item.encrypted)
    if(item.encrypted&&data.password.length<12)return c.invalid('Use pelo menos 12 caracteres.')
    const result=isNew?await api('/backup','POST',data):await api('/backup/'+item.name+'/restore','POST',{...data,folders})
    await load(c)
    go('backup');flash(isNew?'Cópia criada em '+path:'Restaurado em Workspace / '+result.folder)
   }catch(e){return c.invalid(e.message)}
  },isNew?'Criar cópia':'Restaurar')
 }
}
