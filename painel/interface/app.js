
const $=id=>document.getElementById(id)
let atual='',desde=0,info={},ocupado=false,aba='Visão geral',hist=[],pos=0,linhasLog=[],fonte='modrinth',listaCache=[],chave='',cfConfig=false
function el(tag,texto,clique,classe){const e=document.createElement(tag);if(texto!==undefined&&texto!==null)e.textContent=texto;if(clique)e.onclick=clique;if(classe)e.className=classe;return e}
function item(titulo,detalhe,...botoes){
 const d=el('div','',null,'item'),inf=el('div','',null,'item-info'),a=el('div','',null,'acoes')
 inf.append(el('strong',titulo));if(detalhe)inf.append(el('small',detalhe))
 a.append(...botoes);d.append(inf,a);return d}
function vazio(txt){return el('div',txt,null,'empty')}
function toast(msg,tipo=''){const t=el('div',msg,()=>t.remove(),'toast '+tipo);$('toasts').append(t);setTimeout(()=>t.remove(),tipo=='erro'?6000:3500)}
function mb(b){return (b/1048576).toFixed(1)+' MB'}
function subtitulo(s){if(s.bedrock)return'Bedrock';const t=[s.loader,s.versao].filter(Boolean).join(' ');return t?'Java · '+t:'Java'}
async function api(rota,dados,corpo){
 const r=await fetch('/api/'+rota+'?'+new URLSearchParams(dados),corpo===undefined?{}:{method:'POST',headers:{'X-Painel':'1'},body:corpo})
 const j=await r.json();if(j.erro)toast(j.erro,'erro');return j}
const acao=async(a,extra={})=>atual?api(a,{id:atual,ram:$('ram').value,...extra},''):{}
const rapido=t=>acao('comando',{texto:t})

function ver(v){
 $('geral').hidden=v!='geral';$('nova').hidden=v!='nova';$('lixo').hidden=v!='lixo'
 $('ajustes').hidden=v!='ajustes';$('servidor').hidden=v!='s'
 $('navGeral').classList.toggle('ativo',v=='geral')
 $('navNova').classList.toggle('ativo',v=='nova')
 $('navLixo').classList.toggle('ativo',v=='lixo')
 $('navAjustes').classList.toggle('ativo',v=='ajustes')
 if(v!='s')atual=''
 chave=''
}

function setFonte(f){
 fonte=f
 $('srcMr').classList.toggle('ativo',f=='modrinth')
 $('srcCf').classList.toggle('ativo',f=='curseforge')
 $('cfHint').hidden=!(f=='curseforge'&&!cfConfig)
 $('achados').replaceChildren()
}

function cartao(s){
 const d=el('div','',null,'cartao'),top=el('div','',null,'cartao-top'),chips=el('div','',null,'chips'),l=el('div','',null,'linha')
 const stTxt=s.ligado?'Online · '+s.jogadores.length+' jog.':s.fora?'Aberto fora':'Offline'
 top.append(el('b',s.id),el('span',stTxt,null,'chip '+(s.ligado?'on':s.fora?'ext':'')))
 chips.append(el('span',subtitulo(s),null,'chip'))
 if(s.porta)chips.append(el('span','Porta '+s.porta,null,'chip'))
 if(s.uso)chips.append(el('span',s.uso[0]+' GB RAM',null,'chip'))
 l.append(
  el('button',s.ligado?'■ Parar':'▶ Iniciar',()=>api(s.ligado?'parar':'iniciar',{id:s.id,ram:$('ram').value},''),s.ligado?'x':'p'),
  el('button','Gerenciar',()=>escolher(s.id))
 )
 d.append(top,chips,l);return d
}

function renderLista(){
 const q=$('buscaInst').value.trim().toLowerCase()
 const arr=q?listaCache.filter(s=>s.id.toLowerCase().includes(q)):listaCache
 $('lista').replaceChildren(...(arr.length?arr.map(s=>{
  const b=el('button','',()=>escolher(s.id),s.id==atual?'ativo':'')
  const dt=el('span','',null,'dot '+(s.ligado?'on':s.fora?'ext':''))
  const m=el('div','',null,'smeta')
  m.append(el('b',s.id),el('small',subtitulo(s)+(s.ligado?' · '+s.jogadores.length+' online':'')))
  b.append(dt,m);return b
 }):[el('small',q?'Nenhum resultado.':'Sem instâncias ainda.',null,'muted')]))
}

function escolher(id){
 atual=id;desde=0;info={};linhasLog=[];$('log').textContent=''
 $('updates').replaceChildren();$('crashbox').hidden=true
 ver('s');abrir('Visão geral');javas();tipo();carregarDisco()
}

function abrir(n){
 aba=n
 document.querySelectorAll('[data-aba]').forEach(s=>s.hidden=s.dataset.aba!=n)
 $('abas').replaceChildren(...[...document.querySelectorAll('[data-aba]')].map(s=>el('button',s.dataset.aba,()=>abrir(s.dataset.aba),s.dataset.aba==n?'ativo':'')))
 recarregar()
}

function renderLog(){
 const l=$('log'),q=$('filtro').value.trim().toLowerCase()
 const arr=q?linhasLog.filter(x=>x.toLowerCase().includes(q)):linhasLog
 const frag=document.createDocumentFragment()
 for(const txt of arr){
  const sp=document.createElement('span');sp.textContent=txt+'\n'
  if(/DICA:/.test(txt))sp.className='ld'
  else if(/ERRO|ERROR|Exception|FAILED|FATAL/i.test(txt))sp.className='le'
  else if(/WARN|AVISO/i.test(txt))sp.className='lw'
  else if(txt.startsWith('> '))sp.className='lc'
  frag.append(sp)
 }
 l.replaceChildren(frag);if(!$('pausar').checked)l.scrollTop=l.scrollHeight
}

async function carregarAjustes(){
 const j=await api('ajustes',{})
 cfConfig=!!j.cf_configurada
 $('cfStatus').textContent=cfConfig?'Chave configurada e pronta para uso.':'Nenhuma chave configurada.'
 $('senhaStatus').textContent=j.senha_configurada?'Senha ativa para acesso remoto.':'Sem senha (acesso liberado apenas neste PC).'
 $('pastaInfo').textContent='Pasta do painel: '+j.base+(j.onedrive?'  ⚠ Recomendado mover para C:\\Minecraft.':'')
 $('cfHint').hidden=!(fonte=='curseforge'&&!cfConfig)
 carregarPlayit(true)
}
async function carregarPlayit(preencher=false){
 const j=await api('playit',{});if(j.erro)return
 const ch=$('plChip')
 ch.textContent=j.rodando?'Online':j.externo?'Aberto fora':j.encontrado?'Parado':'Não encontrado'
 ch.className='chip '+(j.rodando?'on':j.externo?'ext':'')
 $('plStart').disabled=j.rodando||j.externo
 $('plStop').disabled=!j.rodando
 $('plInfo').textContent=j.encontrado?('Executável: '+j.exe):'Baixe em playit.gg/download, abra uma vez para ativar sua conta ou informe o caminho abaixo.'
 $('plClaim').hidden=!j.claim_url
 if(j.claim_url&&j.claim_url.startsWith('https://playit.gg/claim/')){$('plClaimLink').href=j.claim_url;$('plClaimLink').textContent=j.claim_url}
 if(preencher){$('plJava').value=j.salvo_java||'';$('plBed').value=j.salvo_bedrock||'';$('plExe').value=j.exe_cfg||''}
 const lista=[...new Set([...(j.enderecos||[]),...(j.salvo_java?[j.salvo_java]:[]),...(j.salvo_bedrock?[j.salvo_bedrock]:[])])]
 $('plAddrs').replaceChildren(...lista.map(a=>el('button','📋 '+a,()=>copiarTexto(a),'chip mr')))
 const log=j.log||[]
 $('plLog').hidden=!log.length
 $('plLog').textContent=log.join('\n')
 if(log.length)$('plLog').scrollTop=$('plLog').scrollHeight
}
async function playitAcao(acao){
 const j=await api('playit_acao',{acao},'')
 if(!j.erro)toast(acao=='iniciar'?'playit.gg iniciado.':'playit.gg parado.')
 carregarPlayit()
}
async function salvarPlayit(){
 const j=await api('playit_cfg',{java:$('plJava').value.trim(),bedrock:$('plBed').value.trim(),exe:$('plExe').value.trim()},'')
 if(!j.erro){toast('Configurações do playit salvas.');carregarPlayit(true)}
}
async function copiarTexto(txt){
 try{await navigator.clipboard.writeText(txt);toast('Copiado: '+txt)}
 catch{prompt('Copie o endereço (Ctrl+C):',txt)}
}
async function copiarPlayit(){
 const j=await api('playit',{});if(j.erro)return
 const addr=info.bedrock?(j.salvo_bedrock||''):(j.salvo_java||(j.enderecos&&j.enderecos[0])||'')
 if(!addr){toast('Cole o endereço '+(info.bedrock?'Bedrock':'Java')+' do playit.gg em Ajustes do painel.','aviso');ver('ajustes');carregarAjustes();return}
 copiarTexto(addr)
}
async function salvarCf(){
 const k=$('cfkey').value.trim();if(!k)return toast('Cole a chave da API do CurseForge.','aviso')
 const j=await api('cf_key',{},k);if(j.ok){$('cfkey').value='';toast('Chave do CurseForge salva.');carregarAjustes()}
}
async function limparCf(){if(!confirm('Remover a chave da API do CurseForge?'))return;const j=await api('cf_key',{},'');if(j.ok){toast('Chave removida.');carregarAjustes()}}

async function carregarDisco(){
 const id=atual;if(!id)return
 const j=await api('disco',{id});if(id!=atual||j.erro)return
 $('discoChips').replaceChildren(
  el('span','Mundo: '+mb(j.mundo),null,'chip'),
  el('span',(info.bedrock?'Add-ons: ':'Mods: ')+mb(j.extras),null,'chip'),
  el('span','Backups: '+mb(j.backups),null,'chip')
 )
}

async function tipo(){
 const id=atual,j=await api('tipo',{id});if(id!=atual)return
 $('achados').replaceChildren();$('loader').value=j.loader&&j.loader!='vanilla'?j.loader:'';$('mver').value=j.versao||''
}

async function buscar(){
 if(!pronto())return
 $('achados').replaceChildren(vazio('Buscando em '+(fonte=='curseforge'?'CurseForge':'Modrinth')+'...'))
 const loader=$('loader').value,versao=$('mver').value
 const j=await api('mods',{id:atual,q:$('busca').value,loader,versao,fonte})
 if(j.erro){$('achados').replaceChildren(vazio('Não foi possível buscar.'));return}
 const mods=j.mods||[]
 $('achados').replaceChildren(...(mods.length?mods.map(m=>{
  const det=(m.resumo||'')+(m.cliente=='required'?' · (amigos também precisam instalar)':'')
  const badge=el('span',m.fonte=='curseforge'?'CurseForge':'Modrinth',null,'chip '+(m.fonte=='curseforge'?'cf':'mr'))
  const btn=el('button','Instalar',async()=>{
   await acao('instalar_mod',{projeto:m.id,loader,versao,fonte:m.fonte||fonte})
   toast('Instalação iniciada: '+m.nome)
   setTimeout(recarregar,4000)
  },'p')
  return item(m.nome,det,badge,btn)
 }):[vazio('Nada encontrado para essa versão e carregador.')]))
}

async function checarUpdates(){
 const id=atual;$('updates').replaceChildren(vazio('Verificando atualizações...'))
 const j=await api('mods_updates',{id});if(id!=atual)return
 if(j.erro){$('updates').replaceChildren();return}
 const u=j.updates||[]
 $('updates').replaceChildren(...(u.length?u.map(x=>item('⬆ '+x.atual,'Nova versão: '+x.novo+' ('+x.versao+')',
  el('button','Atualizar',async()=>{const r=await acao('atualizar_mod',{atual:x.atual,url:x.url,novo:x.novo});if(!r.erro){toast('Atualização iniciada.');setTimeout(recarregar,3500)}},'p')
 )):[el('p','Todos os mods do Modrinth estão atualizados.',null,'muted')]))
}

async function bedrock(){if(confirm('Ao baixar você aceita o EULA do Minecraft (aka.ms/MinecraftEULA). Continuar?')){await acao('bedrock');toast('Download do Bedrock iniciado.')}}

async function porLink(){
 const u=$('link').value.trim();if(!u||!atual)return
 const externo=u.includes('modrinth.com')||u.includes('curseforge.com')
 if(externo&&!pronto())return
 const limpo=u.split('?')[0].split('/').at(-1)
 if(!externo&&!confere(limpo))return
 await api('link',{id:atual,loader:$('loader').value,versao:$('mver').value},u)
 $('link').value='';toast('Download pelo link iniciado.');setTimeout(recarregar,4000)
}

function pronto(){const ok=$('loader').value&&$('mver').value.trim();if(!ok)toast('Informe o carregador e a versão do Minecraft.','aviso');return ok}
function confere(n){
 const m=decodeURIComponent(n).match(/mc(\d+\.\d+(?:\.\d+)?)|(?<![\d.])(1\.(?:1[2-9]|2\d)(?:\.\d+)?)(?![\d.])/)
 const v=$('mver').value.trim(),a=m&&(m[1]||m[2])
 return !a||!v||v==a||v.startsWith(a+'.')||confirm(n+' parece ser do Minecraft '+a+', mas a instância é '+v+'. Instalar mesmo assim?')
}

async function lixo(){
 const j=await api('lixeira',{})
 const itens=j.itens||[]
 $('total').textContent='Total ocupado: '+mb(itens.reduce((a,i)=>a+i.bytes,0))+' · '+itens.length+' item(ns)'
 $('itens').replaceChildren(...(itens.length?itens.map(i=>item(i.nome,i.tipo+' · '+i.data+' · '+mb(i.bytes),
  el('button','Restaurar',()=>mexer('lixo_restaurar',i.item)),
  el('button','Excluir de vez',()=>mexer('lixo_excluir',i.item,'Excluir '+i.nome+' para sempre?'),'x')
 )):[vazio('A lixeira está vazia.')]))
}
async function mexer(rota,n,pergunta){if(pergunta&&!confirm(pergunta))return;const j=await api(rota,{item:n},'');if(!j.erro)toast('Concluído.');lixo()}

async function javas(){
 const id=atual,j=await api('javas',{id});if(id!=atual)return
 document.querySelectorAll('.javas').forEach(c=>c.replaceChildren(new Option('Automático (o painel baixa)',''),...j.javas.map(x=>new Option(x.split(/[\\/]/).at(-3),x))))
 const o=j.opcoes||{};$('ram').value=o.ram||localStorage.ram||2;$('jaw').textContent=j.aviso||''
 $('sjava').value=o.java||'';$('flags').value=o.flags||'padrao';$('auto').checked=!!o.auto;$('auto_restart').checked=!!o.auto_restart;$('hora').value=o.hora||''
}
async function definirSenha(){const j=await api('senha',{},$('senha').value);if(j.ok){$('senha').value='';toast('Senha atualizada. Reinicie o painel.');carregarAjustes()}}
async function guardar(){const j=await acao('opcoes',{ram:$('ram').value,java:$('sjava').value,flags:$('flags').value,auto:$('auto').checked?1:'',auto_restart:$('auto_restart').checked?1:'',hora:$('hora').value});if(!j.erro)toast('Opções salvas.')}

async function recarregarCrashes(){
 const id=atual,j=await api('crashes',{id});if(id!=atual)return
 const c=j.crashes||[]
 $('crashes').replaceChildren(...(c.length?c.map(x=>item(x.nome,x.data+' · '+(x.bytes/1024).toFixed(1)+' KB',
  el('button','Ver',async()=>{const r=await api('crash',{id,nome:x.nome});if(!r.erro){$('crashtit').textContent=r.nome;$('crashtxt').textContent=r.texto;$('crashbox').hidden=false}})
 )):[vazio('Nenhum relatório de falha.')]))
}
function copiarCrash(){navigator.clipboard?.writeText($('crashtxt').textContent).then(()=>toast('Relatório copiado.'))}

async function recarregarJogadores(){
 const id=atual,j=await api('jogadores',{id});if(id!=atual)return
 const r=(lista,cmd,tipo)=>lista.length?lista.map(n=>item(n,'',el('button','Remover',async()=>{if(info.ligado)await rapido(cmd+' '+n);else await acao('jogador_remover',{lista:tipo,nome:n});setTimeout(recarregarJogadores,600)},'x'))):[vazio('Lista vazia.')]
 $('jwhite').replaceChildren(...r(j.whitelist||[],info.bedrock?'allowlist remove':'whitelist remove','whitelist'))
 $('jops').replaceChildren(...(j.ops||[]).length?j.ops.map(n=>item(n,info.bedrock?'XUID':'Operador',info.bedrock?el('span',''):el('button','Tirar OP',async()=>{if(info.ligado)await rapido('deop '+n);else await acao('jogador_remover',{lista:'ops',nome:n});setTimeout(recarregarJogadores,600)},'x'))):[vazio('Nenhum operador.')])
 $('jban').replaceChildren(...r(j.banidos||[],'pardon','banidos'))
}

async function recarregar(){
 if(!atual)return
 if(aba=='Visão geral')return carregarDisco()
 if(aba=='Configurações')return props()
 if(aba=='Console')return recarregarCrashes()
 if(aba=='Jogadores')return recarregarJogadores()
 if(aba!='Mods'&&aba!='Backups')return
 const id=atual,j=await api('arquivos',{id});if(id!=atual)return
 if(info.bedrock){
  const a=j.addons||[]
  $('mods').replaceChildren(...(a.length?a.map(x=>item(x.nome,(x.tipo=='resource'?'Textura':'Comportamento')+' · v'+x.versao,
   el('span',x.ativo?'Ativo':'Inativo',null,'chip '+(x.ativo?'on':'')),
   el('button',x.ativo?'Desativar':'Ativar',async()=>{await acao('addon_toggle',{tipo:x.tipo,uuid:x.uuid});recarregar()}),
   el('button','Excluir',async()=>{if(confirm('Mover '+x.nome+' para a lixeira?')){await acao('apagar_addon',{tipo:x.tipo,uuid:x.uuid});recarregar()}},'x')
  )):[vazio('Nenhum add-on instalado.')]))
 }else{
  $('mods').replaceChildren(...(j.mods.length?j.mods.map(m=>item(m,m.endsWith('.disabled')?'Desativado':'Ativo',
   el('button',m.endsWith('.disabled')?'Ativar':'Desativar',async()=>{await acao('mod',{nome:m});recarregar()}),
   el('button','Excluir',()=>apagar('apagar_mod',m),'x')
  )):[vazio('Nenhum mod instalado.')]))
 }
 $('backups').replaceChildren(...(j.backups.length?j.backups.map(b=>item(b,'Backup .zip',
  el('button','Baixar',()=>window.open('/api/backup_baixar?id='+encodeURIComponent(id)+'&nome='+encodeURIComponent(b))),
  el('button','Restaurar',()=>{if(confirm('Restaurar '+b+'? O mundo atual será guardado em outra pasta.'))acao('restaurar',{nome:b})}),
  el('button','Excluir',()=>apagar('apagar_backup',b),'x')
 )):[vazio('Nenhum backup ainda.')]))
}

async function apagar(rota,n){if(confirm('Mover '+n+' para a lixeira?')){await acao(rota,{nome:n});recarregar()}}
async function excluir(){const id=atual
 if(prompt('Isso move a instância e o mundo para a lixeira. Digite "'+id+'" para confirmar:')!==id)return
 const j=await acao('excluir');if(j.ok){toast('Instância movida para a lixeira.');ver('geral')}}
async function renomear(){const n=prompt('Novo nome:',atual);if(!n||n==atual)return
 const j=await acao('renomear',{novo:n});if(j.id){toast('Renomeado para '+j.id);escolher(j.id)}}
function forcar(){if(confirm('Forçar parada pode corromper o mundo. Usar só se o servidor travou. Continuar?'))acao('forcar')}
async function desligar(){if(!confirm('Fechar o server maneger? Os servidores ligados continuam abertos.'))return
 await api('desligar',{},'');document.body.replaceChildren(el('p','server maneger desligado. Pode fechar esta aba.',null,'muted'))}
async function sair(){await api('sair',{},'');location.reload()}
async function criar(){
 const j=await api('criar',{id:$('nome').value,tipo:$('tipo').value,versao:$('versao').value,eula:$('eula').checked?1:'',java:$('njava').value,contato:$('contato').value},'')
 if(j.id){toast('Instância criada: '+j.id);escolher(j.id);abrir('Console')}
}
async function enviar(lista=$('arquivo').files){
 for(const f of lista)if(confere(f.name)){const r=await api('arquivo',{id:atual,nome:f.name},f);if(!r.erro)toast('Enviado: '+f.name)}
 $('arquivo').value='';recarregar()
}
const dp=$('drop');['dragenter','dragover'].forEach(ev=>dp.addEventListener(ev,e=>{e.preventDefault();dp.classList.add('sobre')}))
;['dragleave','drop'].forEach(ev=>dp.addEventListener(ev,e=>{e.preventDefault();dp.classList.remove('sobre')}))
dp.addEventListener('drop',e=>{if(e.dataTransfer?.files?.length)enviar(e.dataTransfer.files)})

const propsMeta={
 motd:['Nome do servidor (MOTD)','text'],
 'server-name':['Nome do servidor','text'],
 'server-port':['Porta','text'],
 'max-players':['Máximo de jogadores','text'],
 gamemode:['Modo de jogo',['survival','creative','adventure','spectator']],
 difficulty:['Dificuldade',['peaceful','easy','normal','hard']],
 pvp:['PvP',['true','false']],
 'online-mode':['Conta original (online-mode)',['true','false']],
 'white-list':['Whitelist',['true','false']],
 'allow-list':['Allowlist',['true','false']],
 'allow-flight':['Permitir voo',['true','false']],
 'view-distance':['Distância de visão','text'],
 'simulation-distance':['Distância de simulação','text'],
 'spawn-protection':['Proteção do spawn','text']
}
async function props(){
 const id=atual,j=await api('props',{id});if(id!=atual)return
 $('texto').value=j.texto
 $('campos').replaceChildren(...Object.keys(propsMeta).flatMap(k=>{
  const m=j.texto.match(new RegExp('^'+k+'=(.*)$','m'));if(!m)return[]
  const [rot,tipo]=propsMeta[k],l=el('label',rot)
  let c
  if(Array.isArray(tipo)){
   c=document.createElement('select')
   for(const op of tipo)c.append(new Option(op,op))
   c.value=m[1].trim()
   if(c.value!=m[1].trim())c.append(new Option(m[1].trim(),m[1].trim(),true,true))
  }else{c=document.createElement('input');c.value=m[1].trim()}
  const upd=()=>{$('texto').value=$('texto').value.replace(new RegExp('^'+k+'=.*$','m'),()=>k+'='+c.value)}
  c.oninput=upd;c.onchange=upd;l.append(c);return[l]
 }))
}
async function salvar(){const j=await api('props',{id:atual},$('texto').value);if(!j.erro)toast('Configurações salvas.')}
function no(a,n=$('jogador').value.trim()){
 if(!n)return toast('Digite o nome do jogador.','aviso')
 if(n.includes(' '))n='"'+n+'"'
 if(a=='allow')a=(info.bedrock?'allowlist':'whitelist')+' add'
 rapido(a+' '+n);setTimeout(recarregarJogadores,600)
}
const todos=a=>api('todos',{acao:a,ram:$('ram').value},'')
async function avisar(){if($('aviso').value){await api('todos',{acao:'avisar',texto:$('aviso').value},'');$('aviso').value='';toast('Aviso enviado.')}}
async function ip(t){
 const j=await api('ip',{id:atual,ts:t});if(!j.ip)return
 try{await navigator.clipboard.writeText(j.ip);toast('Endereço copiado: '+j.ip)}
 catch{prompt('Copie o endereço (Ctrl+C):',j.ip)}
}
$('cmd').onkeydown=e=>{
 const c=e.target
 if(e.key=='Enter'&&c.value){hist.push(c.value);pos=hist.length;rapido(c.value);c.value=''}
 else if(e.key=='ArrowUp'||e.key=='ArrowDown'){e.preventDefault();pos=Math.max(0,Math.min(hist.length,pos+(e.key=='ArrowUp'?-1:1)));c.value=hist[pos]||''}
}
$('ram').value=localStorage.ram||2;$('ram').onchange=()=>localStorage.ram=$('ram').value

async function atualizar(){
 if(ocupado)return;ocupado=true
 try{
  const id=atual,j=await api('estado',{id,desde});if(id!=atual)return
  listaCache=j.lista
  const nova=JSON.stringify([atual,j.lista.map(s=>[s.id,s.ligado,s.fora,s.bedrock,s.loader,s.versao,s.porta,s.jogadores,s.uso])])
  const mudou=nova!=chave;chave=nova
  if(mudou){
   renderLista()
   $('cartoes').replaceChildren(...(j.lista.length?j.lista.map(cartao):[vazio('Nenhum servidor ainda. Clique em "+ Nova instância" para criar.')]))
   $('kTotal').textContent=j.lista.length
   $('kOn').textContent=j.lista.filter(s=>s.ligado).length
   $('kJog').textContent=j.lista.reduce((a,s)=>a+s.jogadores.length,0)
   const ramTot=j.lista.reduce((a,s)=>a+(s.uso?s.uso[0]:0),0)
   $('kRam').textContent=ramTot.toFixed(1)+' GB'
  }
  $('alerta').hidden=!j.onedrive
  info=j.lista.find(s=>s.id==atual);if(!info){info={};return}
  $('titulo').textContent=atual
  $('subserv').textContent=subtitulo(info)+(info.porta?' · Porta '+info.porta:'')
  $('status').textContent=info.ocupado||(info.ligado?'Ligado':info.fora?'Aberto fora':'Desligado')
  $('tempo').textContent=info.ligado?Math.floor(info.tempo/3600)+'h '+Math.floor(info.tempo/60)%60+'min':'—'
  $('qtd').textContent=info.jogadores.length
  $('mem').textContent=info.uso?info.uso[0]+' GB':'—';$('cpu').textContent=info.uso?info.uso[1]+'%':'—'
  document.querySelectorAll('.java').forEach(b=>b.hidden=info.bedrock)
  document.querySelectorAll('.bed').forEach(b=>b.hidden=!info.bedrock)
  $('tmods').textContent=info.bedrock?'Servidor e add-ons':'Mods instalados'
  $('drop').textContent=info.bedrock?'Arraste o servidor (.zip) ou add-on (.mcpack/.mcaddon) aqui, ou clique':'Arraste mods (.jar) aqui, ou clique para escolher'
  if(mudou)$('online').replaceChildren(...(info.jogadores.length?info.jogadores.map(n=>item(n,'Online',el('button','Dar OP',()=>no('op',n)),el('button','Expulsar',()=>no('kick',n),'x'))):[vazio('Ninguém conectado.')]))
  if(j.log.length){linhasLog.push(...j.log.map(x=>x[1]));if(linhasLog.length>1500)linhasLog=linhasLog.slice(-1500);desde=j.log.at(-1)[0];renderLog()}
 }finally{ocupado=false}
}
setInterval(()=>{if(!$('ajustes').hidden)carregarPlayit()},2500)
setInterval(atualizar,1000);atualizar();javas();carregarAjustes()
