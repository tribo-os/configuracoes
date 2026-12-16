export const strings={
 pt:'Layouts|Memorizar tamanho e posição por aplicativo|Divisórias compartilhadas|Largura à esquerda|Altura superior|Nome do layout|Adicionar|Remover|Arraste a divisória entre janelas encaixadas. Clique duas vezes para dividir igualmente.|Escolha as proporções das laterais e dos cantos. Adicione um nome para reutilizá-las e clique em Salvar para aplicar.|Use um nome diferente (até 24 layouts).',
 en:'Layouts|Remember size and position per app|Shared dividers|Left width|Top height|Layout name|Add|Remove|Drag the divider between snapped windows. Double-click to split evenly.|Set the side and corner proportions. Add a name to reuse them and save to apply.|Use a unique name (up to 24 layouts).',
 es:'Diseños|Recordar tamaño y posición por aplicación|Divisores compartidos|Ancho izquierdo|Altura superior|Nombre del diseño|Añadir|Eliminar|Arrastra el divisor entre ventanas acopladas. Haz doble clic para dividir en partes iguales.|Elige las proporciones de lados y esquinas. Añade un nombre para reutilizarlas y guarda para aplicar.|Usa un nombre distinto (hasta 24 diseños).'
}
export function layouts(panel,draft,text,changed){
 panel.innerHTML='<p>'+text[9]+'</p><div class="wm-grid"><span></span><span></span><span></span><span></span></div>'
 const grid=panel.querySelector('.wm-grid')
 function draw(){
   grid.style.gridTemplateColumns=draft.horizontal+'fr '+(100-draft.horizontal)+'fr'
   grid.style.gridTemplateRows=draft.vertical+'fr '+(100-draft.vertical)+'fr'
 }
 draw()
 for(const [i,key] of ['horizontal','vertical'].entries()){
   const label=document.createElement('label')
   label.innerHTML=text[3+i]+'<input type="range" min="20" max="80" data-axis="'+key+'" value="'+draft[key]+'"><span>'+draft[key]+'%</span>'
   label.oninput=e=>{
     e.stopPropagation()
     draft[key]=e.target.valueAsNumber
     e.target.nextElementSibling.textContent=draft[key]+'%'
     draw()
     changed()
   }
   panel.append(label)
 }
 const row=document.createElement('div')
 row.innerHTML='<input maxlength="40" aria-label="'+text[5]+'" placeholder="'+text[5]+'"><button data-add>'+text[6]+'</button>'
 const input=row.firstChild
 row.lastChild.onclick=e=>{
   e.stopPropagation()
   const name=input.value.trim()
   if(!name||draft.layouts.length>=24||draft.layouts.some(l=>l.name===name)){
     input.setCustomValidity(text[10]);input.reportValidity();return
   }
   draft.layouts.push({name,horizontal:draft.horizontal,vertical:draft.vertical})
   changed();layouts(panel,draft,text,changed)
 }
 input.oninput=()=>input.setCustomValidity('')
 panel.append(row)
 draft.layouts.forEach(({name,horizontal,vertical},index)=>{
   const line=document.createElement('div')
   line.innerHTML='<button></button><button>'+text[7]+'</button>'
   line.firstChild.textContent=name+' · '+horizontal+'% × '+vertical+'%'
   line.firstChild.onclick=e=>{
     e.stopPropagation()
     Object.assign(draft,{horizontal,vertical})
     changed();layouts(panel,draft,text,changed)
   }
   line.lastChild.onclick=e=>{
     e.stopPropagation()
     draft.layouts.splice(index,1)
     changed();layouts(panel,draft,text,changed)
   }
   panel.append(line)
 })
}
