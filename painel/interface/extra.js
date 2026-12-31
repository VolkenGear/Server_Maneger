
// Importar e Arquivos
let arqPasta='',arqDe='',arqVisto='',arqAberto=null
const enviarCorpo=(rota,extra,corpo)=>api(rota,{id:atual,...extra},corpo)
const junta=n=>arqPasta?arqPasta+'/'+n:n

async function impEnviar(){
 const f=$('impArq').files[0];if(!f)return
 $('impPrevia').replaceChildren(vazio('Enviando...'))
 const j=await enviarCorpo('importar_enviar',{},f);$('impArq').value=''
 if(j.erro)return $('impPrevia').replaceChildren()
 impMostrar()
}
async function impMostrar(){
 const j=await api('previa',{id:atual});if(j.erro)return $('impPrevia').replaceChildren()
 const lista=el('pre',j.itens.join('\n'));lista.style.maxHeight='30vh'
 $('impPrevia').replaceChildren(el('p',j.itens.length+' item(ns) no pacote. Confira antes de instalar:'),lista,
  el('button','Instalar',async()=>{const r=await enviarCorpo('importar',{},'');if(!r.erro){$('impPrevia').replaceChildren();impAcompanhar()}},'p muda'))
 travar()
}
async function impDesfazer(){if(confirm('Mover para a lixeira o que a última importação adicionou?')){const j=await enviarCorpo('desfazer',{},'');if(!j.erro)toast('Importação desfeita.')}}
async function impSalvarPasta(){const j=await api('pasta_packs',{p:$('impRaiz').value},'');if(!j.erro){toast('Pasta salva.');impPacks()}}
async function impPacks(){
 const j=await api('packs',{id:atual});if(j.erro)return
 $('impPasta').hidden=!j.local
 $('impLista').replaceChildren(...(j.packs.length?j.packs.map(p=>item(p.nome,p.caminho,el('button','Ver conteúdo',async()=>{const r=await enviarCorpo('usar_pack',{p:p.caminho},'');if(!r.erro)impMostrar()}))):[vazio('Nenhum modpack encontrado.')]))
}
async function impCliente(){
 const id=atual;$('impCli').replaceChildren(vazio('Verificando...'))
 const j=await api('cliente',{id});if(j.erro||id!=atual)return $('impCli').replaceChildren()
 if(j.aviso)toast(j.aviso,'aviso')
 $('impCli').replaceChildren(...(j.mods.length?j.mods.map(m=>item(m.nome,m.motivo,el('button','Desativar',async()=>{if(confirm('Desativar '+m.nome+'?')){const r=await enviarCorpo('mod',{nome:m.nome},'');if(!r.erro)impCliente()}},'muda'))):[vazio('Nenhum mod de cliente identificado.')]))
 travar()
}

const parado=()=>!(info.ligado||info.fora||info.ocupado)
function travar(){document.querySelectorAll('.muda').forEach(b=>{b.disabled=!parado();b.title=parado()?'':'Pare o servidor para alterar'})}
function arqIr(p){arqPasta=p;$('arqBusca').value='';arqAtualizar()}
async function arqNova(){const n=prompt('Nome da nova pasta:');if(!n)return;if(/[\\/]/.test(n))return toast('Nome inválido.','erro');await enviarCorpo('arq_pasta',{p:junta(n)},'');arqAtualizar()}

async function arqAtualizar(){
 if(!atual||aba!='Arquivos'||document.hidden)return
 if(arqDe!=atual){arqDe=atual;arqPasta='';arqVisto='';$('arqBusca').value='';$('arqEd').hidden=true}
 const id=atual,p=arqPasta
 const r=await fetch('/api/arq_listar?'+new URLSearchParams({id,p}));const j=await r.json()
 if(id!=atual||p!=arqPasta)return
 if(j.erro){arqPasta='';return}
 const busca=$('arqBusca').value.toLowerCase(),itens=j.itens.filter(x=>x.nome.toLowerCase().includes(busca))
 travar()
 const marca=id+p+parado()+JSON.stringify(itens);if(marca==arqVisto)return;arqVisto=marca
 const partes=p?p.split('/'):[]
 $('arqOnde').replaceChildren(el('button',id,()=>arqIr('')),...partes.map((n,i)=>el('button','› '+n,()=>arqIr(partes.slice(0,i+1).join('/')))))
 $('arqLista').replaceChildren(...(itens.length?itens.map(x=>{
  const c=junta(x.nome),b=[]
  if(x.pasta)b.push(el('button','Abrir',()=>arqIr(c)))
  else b.push(el('button','Editar',()=>arqEditar(c)),el('button','Baixar',()=>window.open('/api/arq_baixar?'+new URLSearchParams({id:atual,p:c}))))
  b.push(el('button','Renomear',async()=>{const n=prompt('Novo nome:',x.nome);if(n&&n!=x.nome){await enviarCorpo('arq_renomear',{p:c,novo:n},'');arqAtualizar()}},'muda'),
   el('button','Apagar',async()=>{if(confirm('Mover '+x.nome+' para a lixeira?')){await enviarCorpo('arq_apagar',{p:c},'');arqAtualizar()}},'x muda'))
  return item((x.pasta?'📁 ':'')+x.nome,(x.pasta?'':mb(x.bytes)+' · ')+new Date(x.quando*1000).toLocaleString('pt-BR'),...b)
 }):[vazio(busca?'Nada encontrado.':'Pasta vazia.')]))
 travar()
}
function arqSubir(){arqPasta=arqPasta.split('/').slice(0,-1).join('/');arqAtualizar()}
async function arqEditar(p){const j=await api('arq_ler',{id:atual,p});if(j.erro)return;arqAberto={id:atual,p};$('arqNome').textContent=p;$('arqTexto').value=j.texto;$('arqEd').hidden=false}
async function arqSalvar(){const j=await api('arq_salvar',arqAberto,$('arqTexto').value);if(!j.erro){toast('Salvo. A versão anterior ficou em .bak');arqAtualizar()}}
async function arqEnviar(){for(const f of $('arqUp').files)await enviarCorpo('arq_enviar',{p:junta(f.name)},f);$('arqUp').value='';arqAtualizar()}
let impVisto=''
async function impAcompanhar(){
 if(!atual||document.hidden)return
 const id=atual,r=await fetch('/api/progresso?'+new URLSearchParams({id}));const j=await r.json()
 if(id!=atual)return
 const marca=id+JSON.stringify(j);if(marca==impVisto)return;impVisto=marca
 if(j.total===undefined)return $('impProg').replaceChildren()
 const partes=[el('p',j.fim?'Importação terminada: '+j.falhas.length+' falha(s).':'Importando '+j.feito+' de '+j.total+': '+j.atual)]
 const barra=el('progress');barra.max=j.total||1;barra.value=j.fim?barra.max:j.feito;barra.style.width='100%';partes.push(barra)
 if(j.falhas.length)partes.push(...j.falhas.map(f=>el('p',f,null,'muted')))
 if(j.fim&&j.falhas.length&&j.pode_repetir)partes.push(el('button','Tentar de novo',async()=>{const r=await enviarCorpo('importar',{},'');if(!r.erro)impVisto=''},'muda'))
 $('impProg').replaceChildren(...partes);travar()
}
async function diagnosticar(){
 const id=atual,j=await api('diagnostico',{id});if(j.erro||id!=atual)return
 $('diag').replaceChildren(...(j.achados.length?j.achados.map(a=>{
  const b=[]
  if(a.instalar)b.push(el('button','Procurar no Modrinth',async()=>{const r=await enviarCorpo('importar_enviar',{},a.instalar+'\n');if(!r.erro){abrir('Importar');impMostrar()}},'muda'))
  if(a.cliente)b.push(el('button','Ver mods de cliente',()=>{abrir('Importar');impCliente()}))
  return item(a.texto,'',...b)
 }):[vazio(j.tem_log?'Nenhum problema conhecido nos logs. Veja o Console.':'Ainda não há logs.')]))
 travar()
}
let diagDe=''
setInterval(()=>{
 if(diagDe!=atual){diagDe=atual;$('diag').replaceChildren();$('impPrevia').replaceChildren();$('impCli').replaceChildren()}
 travar();arqAtualizar();if(aba=='Importar')impAcompanhar()
},1500)
