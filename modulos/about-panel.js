export async function mount(root,{locale,title,esc}){
  const labels=({
    pt:['Computador','Sistema base','Arquitetura','Processadores lógicos','Espaço livre em /','Capacidade de /','Resolução atual','Driver de vídeo'],
    en:['Computer','Base system','Architecture','Logical CPUs','Free space on /','Capacity of /','Current resolution','Display driver'],
    es:['Equipo','Sistema base','Arquitectura','Procesadores lógicos','Espacio libre en /','Capacidad de /','Resolución actual','Controlador de vídeo']
  })[locale];
  const response=await fetch('/api/saci/machine',{cache:'no-store'});
  if(!response.ok)throw Error('HTTP '+response.status);
  const machine=await response.json();
  const display=await fetch('/api/paje/tela',{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null);
  const size=bytes=>(bytes/2**30).toLocaleString(locale,{maximumFractionDigits:1})+' GiB';
  const values=[machine.host,machine.release,machine.arch,machine.cpus,size(machine.disk.free),size(machine.disk.total),
    display?.geometria?.replace('x',' × ')||'—',display?.driver?.toUpperCase()||'—'];
  root.innerHTML=`<header class="section-heading"><h1>${esc(title)}</h1></header>
    <section class="panel"><h2>Tribo OS</h2>${values.map((value,i)=>
      `<div class="setting-row"><span>${labels[i]}</span><strong>${esc(value)}</strong></div>`).join('')}</section>`;
}
