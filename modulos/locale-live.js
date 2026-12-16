const locales={'Português (Brasil)':'pt-BR','English (US)':'en-US','Español (España)':'es-ES','Português (Portugal)':'pt-PT','Français':'fr-FR','Deutsch':'de-DE'}
const codes=Object.values(locales)
const labels=Object.keys(locales)
const countryNames=new Intl.DisplayNames(['pt-BR'],{type:'region'})
const country=code=>code?countryNames.of(code):'Universal'
const city=z=>z.split('/').at(-1).replaceAll('_',' ').replace('Sao Paulo','São Paulo')
const clockUrl='/api/settings/controls/datetime'
let tick

async function clockRequest(body){
 const r=await fetch(clockUrl,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{cache:'no-store'})
 if(!r.ok)throw Error('Relógio · HTTP '+r.status)
 return r.json()
}
function setClock(s,data){
 s.clock=data
 s.zone=data.zone
 s.ntp=data.ntp
 s.clockDate=data.now.slice(0,10)
 s.clockTime=data.now.slice(11,16)
 s.baseTime=Date.parse(data.now)-performance.now()
}
function displayTime(s){
 const now=new Date(s.baseTime+performance.now())
 const fmt=options=>now.toLocaleString(locales[s.format],{...options,timeZone:s.zone})
 return [fmt({hour:'2-digit',minute:'2-digit',second:s.seconds?'2-digit':undefined,hour12:s.hour==='12 horas'}),fmt({weekday:'long',day:'numeric',month:'long',year:'numeric'})]
}
function applySpell(s,p){
 s.spellOn=p.enabled;s.monaco=p.monaco;s.words=p.words;s.engine=p.engine
 s.dict=codes.map(x=>p.installed.includes(x))
 if(!p.installed.includes(locales[s.checkLang]))s.checkLang=labels.find(x=>p.installed.includes(locales[x]))
 s.result=null
}
export async function load(ctx){
 const {current,s,api}=ctx
 clearInterval(tick)
 if(current==='about'){s.machine=await api('/locale/system');return}
 if(current==='spell'){applySpell(s,await api('/locale/spell'));return}
 const [state,prefs]=await Promise.all([clockRequest(),api('/locale/preferences')])
 setClock(s,state)
 const lang=prefs.language||localStorage.getItem('saciLocale')||'pt-BR'
 s.lang=labels[codes.indexOf(lang)]||labels[0]
 s.format=labels[codes.indexOf(prefs.format||lang)]||s.lang
 s.seconds=prefs.seconds;s.hour=prefs.hour12?'12 horas':'24 horas'
 if(!ctx.zones?.length&&!window.TRIBO_TIMEZONES){
  await new Promise((resolve,reject)=>{
   const script=document.createElement('script')
   script.onload=resolve;script.onerror=()=>reject(Error('Catálogo de fusos indisponível.'))
   script.src='/timezones-data.js';document.head.append(script)
  })
 }
 s.tz=(ctx.zones||window.TRIBO_TIMEZONES).filter(z=>state.zones.includes(z[1]))
}
function region(ctx){
 const {s,tab,tabs,box,row,link,select,title,root}=ctx
 const countries=[...new Set(s.tz.map(z=>z[0]))].sort((a,b)=>country(a).localeCompare(country(b),'pt'))
 const cc=s.tz.find(x=>x[1]===s.zone)?.[0]||''
 const menu=(id,label,list)=>'<label>'+label+'<select id="'+id+'">'+list.map(a=>'<option value="'+a[0]+'" '+(a[2]?'selected':'')+'>'+a[1]+'</option>').join('')+'</select></label>'
 const places=s.tz.filter(z=>z[2]!=null&&z[2]>=-60&&z[2]<=85)
 const coords=([,,lat,lon])=>'left:'+((lon+180)/3.6)+'%;top:'+((85-lat)/1.45)+'%'
 const dots=places.map(r=>{const tag=r[1]===s.zone?'b':'i';return '<'+tag+' style="'+coords(r)+'"></'+tag+'>'}).join('')
 if(!tab)queueMicrotask(()=>{
  const map=root.querySelector('#world')
  if(!map)return
  map.onclick=e=>{
   const r=map.getBoundingClientRect(),lat=85-145*(e.clientY-r.top)/r.height,lon=360*(e.clientX-r.left)/r.width-180
   const rad=d=>d*Math.PI/180
   const distance=([,,y,x])=>Math.sin(rad(y-lat)/2)**2+Math.cos(rad(lat))*Math.cos(rad(y))*Math.sin(rad(x-lon)/2)**2
   const zone=places.reduce((a,b)=>distance(a)<distance(b)?a:b)[1]
   applyClock(ctx,zone,s.ntp).catch(err=>ctx.flash(err.message))
  }
 })
 return tabs('Localização','Idioma e formatos')+(tab===0?
 '<div class="world" id="world" role="img" aria-label="Mapa de fusos horários">'+dots+'</div>'+
 '<div class="duo">'+menu('nation','País ou região',countries.map(c=>[c,country(c),c===cc]))+menu('place','Cidade e fuso',s.tz.filter(x=>x[0]===cc).map(x=>[x[1],city(x[1])+' · '+x[1],x[1]===s.zone]))+'</div>'+
 box(row(city(s.zone)+' · '+displayTime(s)[0],'Clique no mapa para selecionar o fuso mais próximo.',link('Data e hora','date'))):
 box(select('lang','Idioma da interface','Tribo OS',labels.slice(0,3)),select('format','Formato regional','Data, números e moeda',labels))+
 title('Exemplo de formatação')+box(row(displayTime(s)[1],new Intl.NumberFormat(locales[s.format],{style:'currency',currency:({'pt-BR':'BRL','en-US':'USD'})[locales[s.format]]||'EUR'}).format(12345.67))))
}
function date({s,$,box,row,toggle,select,link,title,badge,btn}){
 clearInterval(tick)
 tick=setInterval(()=>{
  if(!$('#face')?.isConnected){clearInterval(tick);return}
  const [t,d]=displayTime(s);$('#face').textContent=t;$('#calendar').textContent=d
 },1000)
 const [time,day]=displayTime(s)
 return '<div class="banner clock"><div><small>'+city(s.zone)+' · '+s.zone+'</small><strong id="face">'+time+'</strong><span id="calendar">'+day+'</span></div>'+badge(s.ntp?'Automático':'Manual',s.ntp?'ok':'')+'</div>'+
 box(toggle('ntp','Sincronizar pela rede','Horário do computador'),s.ntp?row('Fonte de horário','Servidor de tempo do sistema',badge(s.clock.running?'NTP ativo':'NTP parado')):'<div class="duo"><label>Data<input id="manualDate" type="date" value="'+s.clockDate+'"></label><label>Hora<input id="manualTime" type="time" value="'+s.clockTime+'"></label>'+btn('Aplicar','clock-save')+'</div>',row('Fuso horário',city(s.zone)+' · '+s.zone,link('Escolher no mapa','region')))+title('Exibição')+box(select('hour','Formato do relógio','',['24 horas','12 horas']),toggle('seconds','Mostrar segundos',''))
}
function about({s,box,row,link,encode}){
 const m=s.machine,size=v=>v?(v/2**30).toLocaleString('pt-BR',{maximumFractionDigits:1})+' GiB':'—'
 return '<div class="banner"><img width="58" src="/tribo-mark.svg" alt=""><div><h2>Tribo OS</h2><p>'+encode(m.host)+'</p></div></div><div class="metrics">'+
 [['Sistema',m.release],['Arquitetura',m.arch],['Memória',size(m.memory)],['Armazenamento',size(m.total)],['Processadores lógicos',m.cpus],['Espaço livre',size(m.free)]].map(([t,v])=>'<section><small>'+t+'</small><h2>'+encode(v??'—')+'</h2></section>').join('')+'</div>'+
 box(row('Saúde do computador','Discos, memória e pacotes',link('Integridade','check')),row('Versões e componentes','Sistema e aplicativos',link('Atualizações','updates')))
}
function spell({s,tabs,tab,box,row,btn,toggle,select,title,encode,note,tools}){
 const installed=labels.filter((x,i)=>s.dict[i])
 return tabs('Dicionários','Dicionário pessoal','Integrações')+[
 box(toggle('spellOn','Verificação ortográfica','Compartilhar dicionários entre os aplicativos do Tribo.'))+
 title('Pacotes de idioma')+box(...labels.map((lang,i)=>row(lang,codes[i]+' · Hunspell / LibreOffice',btn(s.dict[i]?'Desativar':'Instalar','pack:'+i,!s.dict[i])))),
 tools(btn('Adicionar palavra','word',true))+box(s.words.map((w,i)=>row(encode(w),'Dicionário desta conta',btn('Excluir','delWord:'+i))).join('')||row('Dicionário vazio','')),
 box(toggle('monaco','Editores Monaco','Preferência para integrações compatíveis.'),row('Emacs em segundo plano','Servidor indisponível'))+title('Verificar palavra')+
 (!s.engine?note('Hunspell indisponível.'):!s.spellOn||!installed.length?note('Ative a verificação e instale um idioma.'):box(select('checkLang','Idioma','',installed),row('Palavra','', '<input id="spellWord" maxlength="80" value="'+encode(s.checkWord||'')+'">'+btn('Verificar','verify')),s.result?row(s.result.valid?'Palavra reconhecida':'Palavra desconhecida',encode(s.result.suggestions.join(', '))):''))
 ][tab]
}
function changed(){
 parent.postMessage({type:'tribo:locale-saved'},location.origin)
}
async function applyClock(ctx,zone,ntp){
 const {s,render,flash}=ctx
 if(s.savingClock)return
 s.savingClock=true
 try{setClock(s,await clockRequest({zone,ntp}));changed();flash('Relógio atualizado')}
 finally{s.savingClock=false;s.ntp=s.clock.ntp;render()}
}
async function saveSpell(ctx,words){
 const {s,api,flash}=ctx
 applySpell(s,await api('/locale/spell','PUT',{enabled:s.spellOn,monaco:s.monaco,words}))
 flash('Ortografia atualizada')
}
export async function action(ctx,act){
 const {s,el,api,render,flash,ask,field,read,invalid,$,note}=ctx
 const [a,i]=act.split(':')
 if(a==='pack'){
  flash('Atualizando dicionário…')
  applySpell(s,await api('/locale/spell/'+codes[i]+'?enabled='+!s.dict[i],'PUT'))
  return flash('Dicionário atualizado')
 }
 if(a==='delWord')return saveSpell(ctx,s.words.filter((_,j)=>j!==+i))
 if(a==='word')return ask('Adicionar palavra',field('word','Palavra','')+'<p id="invalid"></p>',()=>{
  const w=read('word')
  if(!w||s.words.includes(w))return invalid('Digite uma palavra nova.')
  saveSpell(ctx,[...s.words,w]).catch(e=>flash(e.message))
 })
 if(a==='clock-save'){
  const local_time=$('#manualDate').value+'T'+$('#manualTime').value
  if(local_time.length<16)return flash('Confira data e hora.')
  return ask('Ajustar o relógio deste computador?',note(local_time+' · '+s.zone),()=>{
   api('/locale/manual-clock','POST',{zone:s.zone,local_time}).then(state=>{
    setClock(s,{...s.clock,...state});changed();flash('Relógio atualizado')
   }).catch(e=>flash(e.message))
  })
 }
 if(a==='verify'){
  s.checkWord=$('#spellWord').value.trim()
  s.result=null
  s.result=await api('/locale/check','POST',{language:locales[s.checkLang],word:s.checkWord});return render()
 }
 if(a!=='change'||!el)return
 if(el.id==='place'||el.id==='nation')return applyClock(ctx,el.id==='place'?el.value:s.tz.find(z=>z[0]===el.value)[1],s.ntp)
 const k=el.dataset.k
 if(k==='ntp')return applyClock(ctx,s.zone,s.ntp)
 if(k==='checkLang'){s.result=null;return render()}
 if(['spellOn','monaco'].includes(k))return saveSpell(ctx,s.words)
 if(['lang','format','seconds','hour'].includes(k)){
  await api('/locale/preferences','PUT',{language:locales[s.lang],format:locales[s.format],seconds:s.seconds,hour12:s.hour==='12 horas'})
  changed();flash('Preferências salvas')
 }
}
export const pages={region,date,about,spell}
