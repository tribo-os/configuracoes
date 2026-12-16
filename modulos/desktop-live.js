const labels={files:'Arquivos da biblioteca ou Workspace',network:'Serviços remotos pela API',api:'API do aplicativo',write:'Gravação pela API',microphone:'Microfone',camera:'Câmera'}
const deviceLabels={
  touch:'Tela sensível ao toque',gamepad:'Controles de jogos',tablet:'Tablet de desenho',
  media:'Multimídia',bluetooth:'Bluetooth',cameras:'Câmeras e dispositivos móveis',
  usb:'USB',storage:'Armazenamento',printers:'Impressoras'
}
const preferenceKeys=['recent','usage','motion','focus','underline']
const signal=()=>parent.postMessage({type:'tribo:panel-policy'},location.origin)

export async function load(c){
  const {s,current,api}=c
  if(current==='apps'){
    s.desktopApps=await api('/permissions')
    for(const [i,app] of s.desktopApps.entries()){
      for(const [key,value] of Object.entries(app.access))s['perm_'+i+'_'+key]=value
    }
    if(!s.desktopApps.some(x=>x.id===s.expandedApp))s.expandedApp=s.desktopApps[0]?.id
  }else if(current==='eye'||current==='accessibility'){
    Object.assign(s,await api('/privacy'))
  }else if(current==='updates'){
    s.versions=await api('/updates')
  }else if(Object.hasOwn(deviceLabels,current)){
    s.inventory=await api('/devices/'+current)
  }
}

function apps(c){
  const {s,note,box,row,encode,toggle,badge,icon,svg}=c
  if(!s.desktopApps.length)return box(row('Nenhum aplicativo instalado','A lista é preenchida pela Loja.'))
  return note('Selecione uma linha para revisar os acessos. Reabra o aplicativo após alterar câmera ou microfone.')+
    s.desktopApps.map((app,i)=>{
      const opened=s.expandedApp===app.id
      const keys=Object.keys(app.access)
      const summary=keys.map(k=>badge(labels[k]+' · '+(app.access[k]?'Permitido':'Negado'),app.access[k]?'ok':'warn')).join('')
      const items=keys.map(k=>toggle('perm_'+i+'_'+k,labels[k],k==='write'?'Requer acesso à API.':'')).join('')
      const declared=row('Permissões declaradas',app.declared.map(encode).join(' · ')||'Nenhuma declarada.')
      return '<section class="permission"><button class="appRow" aria-expanded="'+opened+'" data-act="desktop-expand:'+i+'">'+
        icon('apps')+'<b>'+encode(app.name)+'</b><span>'+(summary||badge('Consultar manifesto'))+'</span>'+svg('arrow')+'</button>'+
        (opened?'<div class="caps">'+items+declared+'</div>':'')+'</section>'
    }).join('')
}

function eye(c){
  return c.box(
    c.toggle('recent','Arquivos recentes','Mostrar arquivos recentes no desktop.'),
    c.toggle('usage','Histórico de aplicativos','Permitir o registro dos aplicativos abertos.')
  )+c.note('As preferências da conta são independentes do histórico de sites do Firefox e da auditoria de segurança.')
}

function accessibility(c){
  return c.box(
    c.toggle('motion','Reduzir movimentos','Limitar animações na área de trabalho.'),
    c.toggle('focus','Realçar foco','Destacar o controle selecionado pelo teclado.'),
    c.toggle('underline','Sublinhar links','Ajudar a identificar elementos de navegação.')
  )
}

function updates(c){
  const {s,hero,btn,box,row,encode,badge}=c
  const v=s.versions
  return hero('check','Atualizações','Comparação com o catálogo local.',btn('Verificar agora','desktop-refresh',true))+
    box(row('Atualização integral do sistema','Base, kernel e componentes do Tribo.',badge('Planejada para o futuro')),
        row('Base e kernel','Base · '+encode(v.base)+'<br>Kernel · '+encode(v.kernel)),
        row('Aplicativos da Loja',v.installed+' instalações registradas.',badge(v.applications.length+' revisões diferentes',v.applications.length?'warn':'ok')),
        ...v.applications.map(name=>row(encode(name),'Consulte a revisão na Loja.')))+
    c.note('Sincronize o catálogo na Loja antes de comparar com o GitHub. A verificação não instala atualizações.')
}

function inventory(c){
  const {s,current,hero,btn,box,row,encode}=c
  const report=s.inventory
  const list=report.lines.filter(v=>v.trim())
  const records=list.map((line,i)=>{
    if(current==='storage'){
      const cells=line.trim().split(/\s+/)
      if(!i)return ''
      if(cells.length>=6)return row(encode(cells.slice(5).join(' ')),encode(cells[0]+' · '+cells[3]+' livres de '+cells[1]),c.badge(encode(cells[4])))
    }
    return row(encode(line),'')
  }).join('')
  return hero('net',deviceLabels[current],'Inventário local · '+encode(report.source),btn('Atualizar','desktop-refresh'))+
    box(records||row(report.available?'Nenhum registro encontrado':'Consulta indisponível','Verifique o dispositivo e o serviço correspondente.'))
}
export const pages={apps,eye,accessibility,updates,...Object.fromEntries(Object.keys(deviceLabels).map(k=>[k,inventory]))}

export async function action(c,act){
  const {s,el}=c
  if(act==='desktop-refresh'){await load(c);return c.render()}
  if(act.startsWith('desktop-expand:')){
    const app=s.desktopApps[Number(act.split(':')[1])]
    s.expandedApp=s.expandedApp===app.id?null:app.id
    return c.render()
  }
  if(act!=='change')return
  const key=el.dataset.k
  try{
    if(c.current==='apps'){
      const [,i,permission]=key.split('_')
      const ident=s.desktopApps[i].id
      s.desktopApps=await c.api('/permissions/'+encodeURIComponent(ident),'PUT',{permission,allowed:el.checked})
    }else if(preferenceKeys.includes(key)){
      const prefs=Object.fromEntries(preferenceKeys.map(k=>[k,s[k]]))
      Object.assign(s,await c.api('/privacy','PUT',prefs))
    }else return
    signal()
    c.render()
  }catch(e){
    s[key]=!el.checked
    c.render()
    throw e
  }
}
