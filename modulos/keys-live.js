// Somente metadados públicos ficam em memória. Senhas existem apenas durante a operação.
const kinds = (s,k) => (s.vault || []).filter(x=>x.kind===k)
const password = (id,label) => '<label>'+label+'<input type="password" autocomplete="new-password" id="'+id+'" maxlength="256"></label>'
const warning = '<p id="invalid" role="alert"></p>'
const download = (text,name)=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([text],{type:'text/plain'}))
 a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
export async function load(c){
 if(c.current!=='key')return
 c.s.vault=await c.api('/keys')
 c.s.site=await c.api('/keys/site').catch(()=>null)
}
function ssh(c){
 const {s,hero,btn,box,row,title,note,encode}=c
 const keys=kinds(s,'ssh')
 return hero('key','Minhas chaves SSH','Identidades protegidas por frase secreta.',btn('Criar chave','createKey',true))+
 box(keys.map(x=>row(encode(x.name),x.metadata.algorithm+' · '+encode(x.metadata.comment),btn('Detalhes','details:'+x.id))).join('')||row('Nenhuma chave','Crie uma identidade para começar.'))+
 title('Conexões de saída')+box(row('GitHub','Autenticação Git por chave pública',btn('Vincular GitHub','target:github')),row('Servidor remoto','SSH · inclui hosts de contêineres',btn('Adicionar servidor','target:server')),...kinds(s,'profile').map(x=>row(encode(x.name)+':'+x.metadata.port,encode(x.metadata.user)+' · '+encode(x.metadata.key),btn('Desvincular','remove:'+x.id))))+
 note('Os perfis registram o destino no cofre. A autorização no servidor e a integração com o cliente SSH permanecem externas.')+
 title('Acesso a este PC')+box(row('Chaves públicas autorizadas','Gerencie somente as autorizações criadas aqui. O serviço SSH conserva a configuração atual.',btn('Autorizar chave','grantSSH')),
 ...kinds(s,'ssh_access').map(x=>row('Acesso SSH',encode(x.metadata.fingerprint),btn('Revogar','revoke:'+x.id))))
}
function sites(c){
 const {s,box,row,encode,btn}=c
 const list=kinds(s,'certificate').filter(x=>x.metadata.use!=='Cliente')
 if(s.site)list.unshift({name:s.site.subject,id:'site',metadata:s.site})
 const q=(s.certQuery||'').toLowerCase()
 const items=list.filter(x=>[x.name,x.metadata.serial,x.metadata.issuer,x.metadata.fingerprint].join(' ').toLowerCase().includes(q))
 const page=Math.min(s.certPage||0,Math.max(0,Math.ceil(items.length/6)-1))
 return '<div class="certsearch"><input type="search" id="cert-query" aria-label="Buscar certificado" placeholder="Site, emissor, série ou SHA-256" value="'+encode(s.certQuery||'')+'">'+btn('Buscar','search')+'</div>'+
 '<p>Certificado desta instalação e certificados emitidos pelo cofre. A confiança se aplica apenas ao certificado e ao perfil Firefox selecionados neste PC. Reinicie o navegador após uma alteração.</p>'+
 c.tools(items.length+' resultado(s)',page?btn('Anterior','page:'+(page-1)):'',items.length>(page+1)*6?btn('Próxima','page:'+(page+1)):'')+
 box(items.slice(page*6,page*6+6).map(x=>row(encode(x.name),encode(x.metadata.issuer)+' · '+x.metadata.expires.slice(0,10),btn('Detalhes','details:'+x.id)+btn('Autorizar','trust:'+x.id))).join('')||row('Nenhum certificado',''))+
 c.title('Autorizações do painel')+box(kinds(s,'firefox').map(x=>row(encode(x.name),'Firefox · '+(x.metadata.profile==='kiosk'?'Desktop':'Navegador')+' · '+encode(x.metadata.fingerprint),btn('Revogar','revoke:'+x.id))).join('')||row('Nenhuma autorização',''))
}
function keys(c){
 const {s,tab,tabs,hero,btn,box,row,title,encode,link}=c
 const head=tabs('SSH','Sites','PFX','Autoridades','DarkNode')
 if(tab===0)return head+ssh(c)
 if(tab===1)return head+sites(c)
 if(tab===2)return head+hero('key','Certificados pessoais','Workspace / Certificados · .pfx e .p12',btn('Importar PFX','pick',true))+title('Identidades importadas')+box(kinds(s,'pfx').map(x=>row(encode(x.name),encode(x.metadata.subject),btn('Detalhes','details:'+x.id)+btn('Remover','remove:'+x.id))).join('')||row('Nenhuma identidade importada',''))
 if(tab===4)return head+hero('node','Identidade do DarkNode','A emissão requer domínio confirmado pelo serviço do nó.',link('Abrir DarkNode','node'))+box(row('Autoridades certificadoras','Gerenciar raiz e intermediárias',link('Gerenciar','key',3)))
 return head+c.tools(btn('Criar autoridade','ca',true),btn('Emitir certificado','issue'))+
 title('Cadeias certificadoras')+box(kinds(s,'ca').map(x=>row(encode(x.name),encode(x.metadata.issuer)+' · '+x.metadata.algorithm+' · '+x.metadata.signature,btn('Detalhes','details:'+x.id)+btn('Emitir','issue:'+x.id))).join('')||row('Nenhuma autoridade','Crie primeiro uma raiz privada.'))+
 title('Certificados emitidos')+box(kinds(s,'certificate').map(x=>row(encode(x.name),x.metadata.use+' · '+x.metadata.algorithm+' · '+x.metadata.signature,btn('Detalhes','details:'+x.id)+btn('Reemitir','renew:'+x.id))).join('')||row('Sem emissões',''))
}
function node(c){
 return c.tabs('Nó privado','Serviço local','Ambiente')+c.hero('node',['DarkNode','Servidor privado','Ambiente'][c.tab],['Nenhum domínio confirmado.','O serviço local não está integrado.','Runtime não configurado.'][c.tab],c.link('Identidades','key',4))
}
export const pages={key:keys,node}
function secret(c,id){
 const input=c.$('#'+id)
 const value=input.value
 input.value=''
 return value
}
function issuerMenu(ca,list,id){
 return '<label>Emissora<select id="issuer">'+(ca?'<option value="">Nova raiz</option>':'')+list.map(x=>'<option value="'+x.id+'" '+(id===x.id?'selected':'')+'>'+x.label+'</option>').join('')+'</select></label>'
}
function pki(c,mode,item,save){
 const {s,ask,field,parts,read,encode,note}=c
 const ca=mode==='ca',prior=mode==='renew'?item:null
 const list=kinds(s,'ca').filter(x=>!ca||+x.metadata.depth>0).map(x=>({...x,label:encode(x.name)+' · '+x.metadata.serial.slice(-8)+' · '+x.metadata.algorithm}))
 if(!ca&&!list.length)return c.flash('Crie primeiro uma autoridade.')
 const menu=issuerMenu(ca,list,prior?.metadata.parent||item?.id)
 const details=ca?field('years','Validade em anos','5')+field('depth','Níveis de CA abaixo desta','0',['0','1','2','3','4']):
 field('use','Tipo',prior?.metadata.use||'Site TLS',['Site TLS','Cliente','Servidor e cliente'])+field('days','Validade em dias','90')+field('san','Nomes alternativos DNS/IP, separados por vírgula',prior?.name||'')
 const crypto=parts('Criptografia',field('algo','Chave pública do titular',prior?.metadata.algorithm||'ECDSA P-256',['ECDSA P-256','ECDSA P-384','RSA 3072','RSA 4096']),field('digest','Hash da assinatura','SHA-256',['SHA-256','SHA-384','SHA-512']),password('secret','Senha da nova chave · mínimo 12 caracteres'),password('parentSecret','Senha da emissora · exceto nova raiz'))
 const dn=parts('Identificação do titular',field('org','Organização',''),field('unit','Unidade',''),field('country','País','BR'),field('state','Estado',''),field('city','Cidade',''),field('email','E-mail',''))
 ask(ca?'Criar autoridade certificadora':prior?'Reemitir certificado':'Emitir certificado',parts('Hierarquia',field('name','Nome comum (CN)',prior?.name||''),menu,details)+crypto+dn+(ca?parts('Extensões X.509',field('crl','URL de revogação (CRL)',''),field('ocsp','URL de consulta (OCSP)','')):'')+note('Nova chave privada cifrada no cofre. A emissão não revoga certificados anteriores nem modifica a confiança do sistema.')+warning,()=>{
 const data=Object.fromEntries(['name','org','unit','country','state','city','email',...(ca?['crl','ocsp']:['use','san'])].map(k=>[k,read(k)]))
 Object.assign(data,{password:secret(c,'secret'),issuer_password:secret(c,'parentSecret')||null,issuer:read('issuer')||null,algorithm:read('algo'),digest:read('digest')},ca?{years:+read('years'),depth:+read('depth')}:{days:+read('days')})
 return save(ca?'/authorities':'/certificates',data)
 },ca?'Criar':'Emitir')
}
export async function action(c,act){
 const {s,ask,api,box,row,btn,field,flash,read,encode,note,render}=c
 const [op,id]=act.split(':')
 const item=s.vault?.find(x=>x.id===id)
 const save=async(path,data,method='POST')=>{
  try{
   await api('/keys'+path,method,data)
   await load(c);render();flash('Cofre atualizado')
  }catch(error){return c.invalid(error.message)}
 }
 const confirm=password('administrator','Senha da sua conta administrativa · confirme no PC')+warning
 if(op==='grantSSH')return ask('Autorizar acesso SSH','<label>Chave pública OpenSSH · Ed25519 ou RSA 3072+<input id="publicKey" maxlength="4096" autocomplete="off"></label>'+warning,async()=>{
  const meta=await api('/keys/ssh/preview','POST',{public:read('publicKey')})
  ask('Confirmar acesso à sua conta',box(row('Confira a impressão digital',encode(meta.fingerprint)))+note('O titular terá acesso ao terminal desta conta quando SSH estiver habilitado. Encaminhamentos ficam bloqueados nesta chave.')+confirm,()=>save('/ssh/authorize',{...meta,administrator:secret(c,'administrator')}),'Autorizar')
 },'Conferir chave')
 if(op==='trust'){
  const meta=item?.metadata||s.site
  return ask('Confiar neste certificado TLS',box(row(encode(meta.subject),encode(meta.fingerprint)))+field('profile','Perfil Firefox','Desktop',['Desktop','Navegador'])+note('A confiança vale só para este certificado, em todos os nomes cobertos por ele.')+confirm,()=>save('/firefox',{certificate:id,profile:read('profile')==='Desktop'?'kiosk':'curupira',fingerprint:meta.fingerprint,administrator:secret(c,'administrator')}),'Autorizar')
 }
 if(op==='revoke'&&item)return ask('Revogar autorização',box(row(item.kind==='firefox'?'Firefox · '+encode(item.metadata.profile):'SSH',encode(item.metadata.fingerprint)))+confirm,()=>save('/revoke/'+id,{administrator:secret(c,'administrator')}),'Revogar')
 if(op==='search'||(act==='change'&&c.el?.id==='cert-query')){s.certQuery=read('cert-query');s.certPage=0;return render()}
 if(op==='page'){s.certPage=Number(id);return render()}
 if(op==='createKey')return ask('Criar chave SSH','<div class="editor">'+field('keyName','Nome','Desenvolvimento')+field('algorithm','Algoritmo','Ed25519',['Ed25519','RSA 4096'])+field('comment','Comentário','')+password('secret','Frase secreta · mínimo 12 caracteres')+'</div>'+warning,()=>save('/ssh',{name:read('keyName'),algorithm:read('algorithm'),comment:read('comment'),password:secret(c,'secret')}),'Criar chave')
 if(op==='details'){
  const x=item?.metadata||s.site
  if(!x)return
  const content=item?.kind==='ssh'?row('Chave pública',encode(x.public)):row('Titular',encode(x.subject))+row('Emissora',encode(x.issuer))+row('Validade',x.starts.slice(0,10)+' — '+x.expires.slice(0,10))+row('Número de série',x.serial)+row('SHA-256',x.fingerprint)+row('Assinatura',x.signature)
  return ask(item?.kind==='ssh'?'Identidade SSH':'Certificado',box(content),()=>download(x.public+(x.chain||''),item?.kind==='ssh'?'tribo.pub':'certificado.pem'),'Baixar parte pública')
 }
 if(op==='target'){
  const github=id==='github',keys=kinds(s,'ssh')
  if(!keys.length)return flash('Crie uma identidade primeiro.')
  const choices=keys.map(x=>encode(x.name)+' · '+x.id.slice(-8))
  return ask(github?'Vincular GitHub':'Adicionar servidor',field('which','Identidade',choices[0],choices)+(github?note('git@github.com'):field('hostname','Servidor','')+field('login','Usuário','')+field('port','Porta','22'))+note('Cadastre a chave pública no destino. Este perfil não modifica o servidor.')+warning,()=>save('/profiles',{key:keys[c.$('#which').selectedIndex].id,host:github?'github.com':read('hostname'),user:github?'git':read('login'),port:github?22:+read('port')}),'Salvar perfil')
 }
 if(op==='pick'){
  const files=await api('/keys/pfx')
  if(!files.length)return flash('Coloque um PFX em Workspace / Certificados.')
  const options=files.map(encode)
  return ask('Importar PFX',field('file','Workspace / Certificados',options[0],options)+password('unlock','Senha do arquivo')+password('secret','Nova senha do cofre · mínimo 12 caracteres')+warning,()=>save('/pfx',{file:files[c.$('#file').selectedIndex],password:secret(c,'unlock'),protection:secret(c,'secret')}),'Importar')
 }
 if(op==='remove'&&item)return ask('Remover do cofre?',note(encode(item.name)),()=>save('/'+item.kind+'/'+item.id,undefined,'DELETE'),'Remover')
 if(['ca','issue','renew'].includes(op))return pki(c,op,item,save)
}
