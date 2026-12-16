const base='/darknode/tor'
export async function loadTor(c){
 c.s.tor=await c.api(base)
 if(c.s.tor.instances?.some(x=>x.active))poll(c)
}

function poll(c){
 clearTimeout(c.s.torTimer)
 c.s.torTimer=setTimeout(async()=>{
  if(!c.active())return
  try{
   const state=await c.api(base)
   if(!c.active())return
   c.s.tor=state
   if(c.tab===0)c.render()
   if(state.installation?.busy||state.instances?.some(x=>x.active))poll(c)
  }catch(error){if(c.active())c.flash(error.message)}
 },3000)
}

export function wizard(c){
 const {s,box,row,btn,note,hero,encode,tools}=c
 const n=s.tor
 if(n.other)return note('Outro administrador gerencia o nó deste computador.')
 const rows=n.instances
 const header=hero('node',rows.length?'Instâncias neste computador':'Crie seu primeiro DarkNode',
  rows.length?rows.filter(x=>x.active).length+' em execução · '+rows.length+' cadastradas':'Escolha um nome para gerar seu ID e endereço. Você decide quando publicar.',
  btn('Atualizar','torRefresh'))
 const actions=tools(btn('Criar DarkNode','torCreate',true),btn('Importar identidade','torImport'))
 const install=n.installed?'':box(row('Instalar Tor','Necessário para gerar e publicar endereços.',n.installation.busy?'<progress></progress>':btn('Instalar','torInstall',true)))+note(n.installation.lines.map(encode).join('<br>'))
 const cards=rows.map(x=>{
  const id=x.domain.split('.')[0]
  const action=(label,key,primary=false)=>btn(label,key+':'+x.ref,primary)
  const status=x.active?(x.progress===100?'Conectado ao Tor':'Conectando · '+x.progress+'%'):'Parado'
  return box(row(encode(x.name),x.container?'Nginx · Docker':'Página local do Tribo',c.badge(status,x.active&&x.progress===100?'ok':'')),
   row('ID do nó',encode(id)||'Identidade indisponível',id?action('Copiar ID','torID'):''),
   row('Endereço Tor',id?'http://'+encode(x.domain)+'/':'—',id?action('Copiar URL','torCopy'):''),
   row('Inicialização automática',x.auto?'Ativada com a publicação':'Desativada',
    x.active||x.auto?action('Parar e desativar','torStop'):tools(action('Exportar','torExport'),n.installed&&id?action('Publicar','torSetup',true):'')))
 }).join('')
 return header+install+(n.installed?actions:'')+cards+
 note('O ID é a parte do endereço antes de .onion. Compartilhe a URL para acesso pelo Tor Browser. O pacote de migração contém a chave privada e deve ficar protegido.')
}

export async function torAction(c,op,password,secret,warning,id){
 const {s,api,render,ask,box,row,note,flash,invalid}=c
 const n=s.tor
 if(op==='torRefresh'){await loadTor(c);return render()}
 const item=n.instances?.find(x=>x.ref===id)
 if(op==='torCopy'||op==='torID'){
  await navigator.clipboard.writeText(op==='torID'?item.domain.split('.')[0]:'http://'+item.domain+'/')
  return flash(op==='torID'?'ID copiado':'Endereço copiado')
 }
 const move=op==='torExport'||op==='torImport'
 const path={torCreate:'create',torInstall:'install',torSetup:'publish',torStop:'stop',torImport:'import',torExport:'export'}[op]
 const admin=password('administrator','Senha da conta administrativa · confirme no PC')
 const title={create:'Criar DarkNode',install:'Instalar Tor',publish:'Publicar na rede Tor',stop:'Parar o nó',import:'Migrar para este computador',export:'Transferir para outro computador'}[path]
 const input=path==='create'?c.field('nodeName','Nome da instância','Meu nó')+
  (n.docker?c.field('runtime','Servidor','Nginx em Docker',['Nginx em Docker','Página local']):note('Servidor local do Tribo · Docker indisponível neste computador.')):path==='import'?'<label>Pacote cifrado<textarea id="package" maxlength="512"></textarea></label>':''
 const message=path==='create'?'Seu endereço será criado sem publicação. Ele aparecerá em Meus nós.':path==='install'?'Instalar o pacote oficial e suas dependências pelo FreeBSD.':move?'Guarde o pacote e a senha separadamente. Mantenha o nó de origem desligado após a transferência.':
 path==='publish'?'Qualquer pessoa com o endereço poderá ver a página pública. O serviço iniciará com o Tribo.':'O endereço será preservado. O serviço ficará desligado até você iniciá-lo novamente.'
 ask(title,note(message)+input+(move?password('passphrase','Senha de transferência · mínimo 16 caracteres'):'')+admin+warning,async()=>{
  const data={administrator:secret(c,'administrator')}
  if(path==='create')Object.assign(data,{name:c.read('nodeName'),container:n.docker&&c.read('runtime')==='Nginx em Docker'})
  if(move)data.password=secret(c,'passphrase')
  if(path==='import')data.package=c.read('package')
  try{
   if(path==='install'){c.root.querySelector('dialog h2')?.insertAdjacentHTML('afterend','<progress></progress>');poll(c)}
   const result=await api(base+'/'+(item?item.ref+'/':'')+path,'POST',data)
   if(path==='export'){
    ask('Identidade protegida',box(row('Copie o pacote para o destino','<textarea id="bundle" readonly>'+c.encode(result.package)+'</textarea>'))+warning,async()=>{
     try{await navigator.clipboard.writeText(result.package);flash('Pacote copiado')}catch{return invalid('Selecione e copie o texto manualmente.')}
    },'Copiar')
    return
   }
   s.tor=result
   render()
   if(result.instances?.some(x=>x.active))poll(c)
  }catch(error){return invalid(error.message)}
 },path==='publish'?'Publicar e iniciar automaticamente':path==='create'?'Gerar ID':'Confirmar')
}
