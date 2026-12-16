const endpoint='/security/clamav'
const folders={'Workspace inteiro':'@workspace',Downloads:'Downloads',Documentos:'Documents',Imagens:'Pictures',Músicas:'Music',Vídeos:'Videos',Projetos:'Projects',Livros:'Books','Área de trabalho':'Desktop','Modelos 3D':'Models3D'}
const labels={install:'Instalação',update:'Atualização de assinaturas',scan:'Verificação'}
const ready=a=>['daily','main'].every(k=>a.signatures.some(name=>name.startsWith(k+'.')))

function progress(c,j){
  if(!j)return ''
  const log=j.lines.map(c.encode).join('\n')
  return c.box(c.row(labels[j.operation]+(j.path==='@workspace'?' · Workspace inteiro':''),c.encode(j.step),c.badge(j.completed+' / '+j.total+' etapas')),
    '<div style="padding:0 16px 14px"><progress aria-label="Etapas concluídas" style="width:100%;accent-color:var(--paje-color-primary)" max="'+j.total+'" value="'+j.completed+'"></progress>'+
    '<details open id="av-details"><summary>Log da operação · '+c.encode(new Date(j.started).toLocaleString())+'</summary>'+
    '<pre role="log" tabindex="0" style="max-height:170px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9em" id="av-log">'+log+'</pre></details></div>')
}

export function scan(c){
  const {s,hero,tabs,box,row,note,select,btn,encode}=c
  const a=s.av
  if(!a)return note('O serviço do ClamAV requer a atualização do sistema.')
  const status=!a.installed?'ClamAV não instalado':ready(a)?'ClamAV · sob demanda':'ClamAV · faltam assinaturas'
  const main=!a.installed?btn('Instalar ClamAV','av:install',true):btn('Atualizar assinaturas','av:update',!ready(a))
  const job=a.job
  const last=a.scan
  const before=hero('scan',status,a.busy?'Operação em andamento':a.signatures.join(' · ')||'Base local indisponível',a.busy?'':main)
  const target=s.avTarget
  const result=last?box(row(last.path==='@workspace'?'Workspace inteiro':encode(last.path),encode(last.step),c.badge(String(last.detections.length)+' detecções listadas')),
    ...last.detections.map((item,i)=>row(encode(item),'',s.vault.some(x=>item.startsWith(x.path+': '))?c.badge('Isolado'):btn('Isolar','av:isolate-'+i)))):note('Nenhuma verificação registrada.')
  return before+tabs('Painel','Detecções','Quarentena','Saci','Assinaturas','Vulnerabilidades')+
    (a.busy||[0,4].includes(c.tab)?progress(c,job):'')+[
    box(target?row('Selecionado no Saci',encode(target),btn('Trocar pasta','av:clear')):select('secFolder','Local da verificação','Workspace inteiro inclui a raiz e todas as subpastas, sem seguir links.',Object.keys(folders)),
      row('Verificação','Os arquivos originais serão preservados.',a.installed&&ready(a)&&!a.busy?btn('Verificar agora','av:scan',true):''))+
      note('Você pode fechar o painel e voltar para acompanhar o progresso.'),
    result+(a.busy?'':progress(c,last)),
    s.vault.length?box(...s.vault.map(x=>row(encode(x.path),encode(x.at)+(x.sha256?' · '+x.size+' bytes<br><span style="overflow-wrap:anywhere">SHA-256 · '+encode(x.sha256)+'</span>':' · Sem hash anterior'),btn('Restaurar','av:restore-'+x.key)))):note('Nenhum arquivo isolado. A verificação não move nem exclui arquivos automaticamente.'),
    note('No Saci atualizado, clique com o botão direito no arquivo ou na pasta do Workspace e escolha Verificar com ClamAV.'),
    box(row('FreshClam','Assinaturas oficiais armazenadas no computador.',c.badge(ready(a)?'Base disponível':'Base incompleta')),
      ...a.signatures.map(name=>row(encode(name),'Banco de assinaturas'))),
    box(row('Pacotes e vulnerabilidades','Consulta a base local do pkg audit.',btn('Revisar pacotes','probe:audit',true)))+
      (s.secReports.audit?note(encode(s.secReports.audit.detail)):'')
  ][c.tab]
}

function monitor(c){
  clearTimeout(c.s.avTimer)
  if(!c.s.av?.busy)return
  c.s.avTimer=setTimeout(async()=>{
    if(!c.active())return
    try{
      const a=await c.api(endpoint+'/status')
      if(!c.active())return
      const log=c.$('#av-log')
      const follow=!log||log.scrollHeight-log.scrollTop-log.clientHeight<10
      const top=log?.scrollTop||0
      const open=c.$('#av-details')?.open??true
      c.s.av=a
      c.render()
      if(c.$('#av-details'))c.$('#av-details').open=open
      const output=c.$('#av-log')
      if(output)output.scrollTop=follow?output.scrollHeight:top
    }catch(err){c.flash(err.message)}
    monitor(c)
  },1100)
}

export async function loadAV(c){
  c.s.av=await c.api(endpoint+'/status').catch(()=>null)
  c.s.vault=c.s.av?await c.api(endpoint+'/quarantine'):[]
  c.s.secFolder='Downloads'
  c.s.avTarget=sessionStorage.getItem('tribo:scan')||''
  sessionStorage.removeItem('tribo:scan')
  monitor(c)
}
export function startAV(c,op){
  if(op.startsWith('isolate-')||op.startsWith('restore-')){
    const [mode,value]=op.split('-')
    const restore=mode==='restore'
    const path=restore?c.s.vault.find(x=>x.key===value).path:c.s.av.scan.detections[Number(value)]
    return c.ask(restore?'Restaurar arquivo detectado?':'Mover para a quarentena?',c.note(c.encode(path))+
      c.note(restore?'O arquivo pode conter ameaças. Ele voltará à pasta original com acesso privado, sem execução e sem substituir arquivos.':'O arquivo ficará fora do Workspace sob outro nome. A cópia será verificada antes de remover o original.'),async()=>{
        c.s.vault=await c.api(endpoint+'/quarantine'+(restore?'/'+value+'/restore':''),'POST',restore?undefined:{scan_id:c.s.av.scan.id,index:Number(value)})
        c.render()
      },restore?'Restaurar':'Isolar')
  }
  if(op==='clear'){c.s.avTarget='';c.s.secFolder='Workspace inteiro';return c.render()}
  const run=async()=>{
    const path=op==='scan'?c.s.avTarget||folders[c.s.secFolder||'Downloads']:''
    const job=await c.api(endpoint+'/jobs','POST',{operation:op,path})
    Object.assign(c.s.av,{job,busy:true})
    c.render()
    monitor(c)
  }
  if(op==='install')return c.ask('Instalar ClamAV?',c.note('O FreeBSD instalará o antivírus e as dependências. O FreshClam baixará as assinaturas oficiais. Reserve 1 GiB livre.'),run,'Instalar')
  return run()
}
