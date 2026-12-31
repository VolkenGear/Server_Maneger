import hmac, ipaddress, json, os, re, secrets, shutil, socket, subprocess, threading, time, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from .base import BASE, FALHAS, INST, LIMITES, PORTA, SEGREDO, SESSAO_TTL, SESSOES, TRAVA, resumo
from .playit import PLAYIT
from .util import aviso_java, conferir_nome, detectar, extrair_zip_seguro, javas, ram_de, salvar_ajustes
from .mods import baixar_bedrock, buscar_cf, buscar_mods, cf_key, instalar_cf, instalar_link, instalar_mod
from .lixeira import item_lixeira, listar_lixeira, lixeira, origens
from .servidores import servidores
from . import arquivos, importar, diagnostico


def _ler(nome):
    return (Path(__file__).parent / "interface" / nome).read_text("utf-8")


PAGINA = _ler("pagina.html").replace("/*CSS*/", _ler("estilo.css"), 1).replace("/*JS*/", _ler("app.js") + _ler("extra.js"), 1)


def acao_lixeira(rota, nome):
    if rota == "lixo_esvaziar":
        for i in listar_lixeira():
            acao_lixeira("lixo_excluir", i["item"])
        return
    alvo = item_lixeira(nome)
    mapa = origens()
    if rota == "lixo_excluir":
        shutil.rmtree(alvo) if alvo.is_dir() else alvo.unlink()
    else:
        nome_original = nome.split("_", 1)[-1]
        rel = mapa.get(nome) or (f"instancias/{nome_original}" if alvo.is_dir() else None)
        if not rel:
            raise ValueError("Item antigo sem origem registrada: recupere pela pasta lixeira.")
        destino = BASE / rel
        if destino.exists() or (alvo.is_dir() and nome_original in servidores()):
            raise ValueError("Já existe algo com esse nome.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        alvo.rename(destino)
    mapa.pop(nome, None)
    origens(mapa)


class Rede(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"  # no Windows, impede duas cópias na mesma porta


class Web(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def responder(self, dados, tipo="application/json"):
        corpo = (dados if isinstance(dados, str) else json.dumps(dados)).encode()
        self.send_response(200)
        self.send_header("Content-Type", tipo + "; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def local(self):  # pedido feito neste PC
        return (self.client_address[0] == "127.0.0.1"
                and self.headers.get("Host") in (f"127.0.0.1:{PORTA}", f"localhost:{PORTA}"))

    def autorizado(self):
        if self.local():
            return True
        try:  # de fora, só por endereço IP (evita sites maliciosos) e com login
            ipaddress.ip_address(urlparse("http://" + self.headers.get("Host", "")).hostname or "")
        except ValueError:
            return False
        cookie = re.search(r"sessao=([\w-]+)", self.headers.get("Cookie", ""))
        if not cookie:
            return False
        agora = time.time()
        with TRAVA:
            exp = SESSOES.get(cookie[1])
            if exp and exp > agora:
                return True
            SESSOES.pop(cookie[1], None)
            return False

    def entrar(self):
        agora = time.time()
        try:
            n = int(self.headers.get("Content-Length", 0))
        except ValueError:
            n = -1
        if not 0 <= n <= 2000:
            return self.send_error(400)
        senha = parse_qs(self.rfile.read(n).decode("utf-8", "replace")).get("senha", [""])[0]
        dados = json.loads(SEGREDO.read_text()) if SEGREDO.exists() else None
        with TRAVA:
            FALHAS[:] = [t for t in FALHAS if agora - t < 300]
            bloqueado = len(FALHAS) >= 5
        if bloqueado or not dados or not hmac.compare_digest(resumo(senha, dados["sal"]), dados["hash"]):
            with TRAVA:
                FALHAS.append(agora)
            time.sleep(1)
            return self.send_error(403, "Senha incorreta ou muitas tentativas")
        token = secrets.token_urlsafe(32)
        with TRAVA:
            for k in [k for k, exp in SESSOES.items() if exp <= agora]:
                del SESSOES[k]
            SESSOES[token] = agora + SESSAO_TTL
        self.send_response(303)
        self.send_header("Set-Cookie", f"sessao={token}; HttpOnly; SameSite=Strict; Path=/")
        self.send_header("Location", "/")
        self.end_headers()

    def enviar_arquivo(self, caminho, nome_download, tipo="application/octet-stream"):
        tam = caminho.stat().st_size
        nome_limpo = re.sub(r'[^\w.\- ]+', '_', nome_download)
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Disposition", f'attachment; filename="{nome_limpo}"')
        self.send_header("Content-Length", str(tam))
        self.end_headers()
        with open(caminho, "rb") as f:
            while parte := f.read(65536):
                self.wfile.write(parte)

    def dados(self):
        u = urlparse(self.path)
        return u.path, {k: v[0] for k, v in parse_qs(u.query, keep_blank_values=True).items()}

    def do_GET(self):
        rota, q = self.dados()
        if not self.autorizado():
            if rota == "/":
                return self.responder("""<!doctype html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>server maneger</title><link rel=icon href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%230b111b'/%3E%3Crect x='6' y='7' width='20' height='7' rx='2' fill='%2310b981'/%3E%3Crect x='6' y='18' width='20' height='7' rx='2' fill='%2338bdf8'/%3E%3Ccircle cx='11' cy='10.5' r='1.5' fill='%2304130d'/%3E%3Ccircle cx='11' cy='21.5' r='1.5' fill='%2304130d'/%3E%3C/svg%3E"><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(ellipse at top,#102331 0%,#090c12 58%);color:#e8eef7;font:14px Inter,'Segoe UI',system-ui,sans-serif}.card{background:#0f141d;border:1px solid rgba(255,255,255,.08);border-radius:18px;padding:32px;width:min(360px,92vw);box-shadow:0 24px 60px rgba(0,0,0,.55)}.brand{display:flex;align-items:center;gap:12px;margin-bottom:20px;font-size:20px;font-weight:700;letter-spacing:-.02em}input,button{width:100%;padding:12px 14px;border-radius:10px;border:1px solid rgba(255,255,255,.1);background:#151b26;color:#e8eef7;font:inherit;box-sizing:border-box}input{margin-bottom:12px}button{background:linear-gradient(135deg,#10b981,#06b6d4);color:#03120e;font-weight:700;border:none;cursor:pointer}p{margin:0 0 18px;color:#8fa0b5;font-size:13px}</style><form class=card method=post action=/login><div class=brand><svg width=34 height=34 viewBox="0 0 32 32"><rect width=32 height=32 rx=9 fill="#12212b"/><rect x=6 y=7 width=20 height=7 rx=2 fill="#10b981"/><rect x=6 y=18 width=20 height=7 rx=2 fill="#38bdf8"/><circle cx=11 cy=10.5 r=1.5 fill="#04130d"/><circle cx=11 cy=21.5 r=1.5 fill="#04130d"/></svg><span>server maneger</span></div><p>Digite sua senha para acessar o painel.</p><input type=password name=senha placeholder="Senha de acesso" autofocus><button>Entrar</button></form>""", "text/html")
            return self.send_error(403)
        if rota == "/":
            return self.responder(PAGINA, "text/html")
        todos = servidores()
        s = todos.get(q.get("id"))
        if rota in ("/api/arq_listar", "/api/arq_ler", "/api/arq_baixar", "/api/previa", "/api/cliente", "/api/packs", "/api/progresso", "/api/diagnostico"):
            if not s:
                return self.responder({"erro": "Instância não encontrada."})
            try:
                if rota == "/api/arq_baixar":
                    arq = arquivos.caminho(s, q.get("p"))
                    return self.enviar_arquivo(arq, arq.name)
                if rota == "/api/arq_listar":
                    return self.responder({"itens": arquivos.listar(s, q.get("p"))})
                if rota == "/api/arq_ler":
                    return self.responder({"texto": arquivos.ler(s, q.get("p"))})
                if rota == "/api/previa":
                    return self.responder(importar.analisar(s))
                if rota == "/api/progresso":
                    return self.responder(importar.progresso(s))
                if rota == "/api/diagnostico":
                    return self.responder(diagnostico.diagnosticar(s))
                if rota == "/api/cliente":
                    return self.responder(importar.mods_de_cliente(s))
                return self.responder({"packs": importar.packs(), "local": self.local(),
                                       "raizes": [str(r) for r in importar.raizes()]})
            except Exception as e:
                return self.responder({"erro": str(e)})
        if rota == "/api/props":
            arq = s.pasta / "server.properties" if s else None
            return self.responder({"texto": arq.read_text("utf-8", "replace") if arq and arq.exists() else ""})
        if rota == "/api/ajustes":
            return self.responder({
                "cf_configurada": bool(cf_key()),
                "senha_configurada": SEGREDO.exists(),
                "base": str(BASE),
                "onedrive": "onedrive" in str(BASE).lower(),
            })
        if rota == "/api/playit":
            return self.responder(PLAYIT.status())
        if rota == "/api/disco":
            if not s:
                return self.responder({"erro": "Instância não encontrada."})
            return self.responder(s.uso_disco())
        if rota == "/api/javas":
            return self.responder({"aviso": aviso_java(s), "javas": javas(), "opcoes": s.opcoes() if s else {}})
        if rota == "/api/lixeira":
            return self.responder({"itens": listar_lixeira()})
        if rota == "/api/mods":
            fonte = q.get("fonte", "modrinth")
            try:
                if fonte == "curseforge":
                    return self.responder({"mods": buscar_cf(q.get("q", ""), q.get("loader"), q.get("versao")), "fonte": "curseforge"})
                mods = [{**m, "fonte": "modrinth"} for m in buscar_mods(q.get("q", ""), q.get("loader"), q.get("versao"))]
                return self.responder({"mods": mods, "fonte": "modrinth"})
            except Exception as e:
                return self.responder({"erro": f"{'CurseForge' if fonte == 'curseforge' else 'Modrinth'}: {e}"})
        if rota == "/api/mods_updates":
            if not s:
                return self.responder({"erro": "Instância não encontrada."})
            try:
                return self.responder({"updates": s.verificar_atualizacoes()})
            except Exception as e:
                return self.responder({"erro": f"Atualizações: {e}"})
        if rota == "/api/tipo":
            return self.responder(detectar(s) if s and not s.bedrock else {})
        if rota == "/api/arquivos":
            mods = sorted(f.name for f in s.extras().glob("*.jar*")) if s and not s.bedrock else []
            addons = s.addons() if s and s.bedrock else []
            return self.responder({"mods": mods, "addons": addons, "backups": s.backups() if s else []})
        if rota == "/api/jogadores":
            return self.responder(s.jogadores_listas() if s else {"whitelist": [], "ops": [], "banidos": []})
        if rota == "/api/crashes":
            return self.responder({"crashes": s.crashes() if s else []})
        if rota == "/api/crash":
            if not s:
                return self.responder({"erro": "Instância não encontrada."})
            try:
                return self.responder({"nome": q.get("nome", ""), "texto": s.ler_crash(q.get("nome", ""))})
            except Exception as e:
                return self.responder({"erro": str(e)})
        if rota == "/api/backup_baixar":
            nome = q.get("nome", "")
            if not s or nome not in s.backups():
                return self.send_error(404)
            return self.enviar_arquivo(BASE / "backups" / nome, nome, "application/zip")
        if rota == "/api/log_baixar":
            if not s:
                return self.send_error(404)
            for arq in (s.pasta / "logs" / "latest.log", s.pasta / "painel_console.log"):
                if arq.is_file():
                    return self.enviar_arquivo(arq, f"{s.nome}_{arq.name}", "text/plain; charset=utf-8")
            return self.send_error(404)
        if rota == "/api/ip":
            try:
                if q.get("ts"):
                    ip = subprocess.check_output(["tailscale", "ip", "-4"], text=True, timeout=5).split()[0]
                else:
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as c:
                        c.connect(("8.8.8.8", 80))
                        ip = c.getsockname()[0]
            except (OSError, subprocess.SubprocessError, IndexError):
                return self.responder({"erro": "IP não encontrado."})
            porta = s.props().get("server-port", "19132" if s.bedrock else "25565") if s else ""
            return self.responder({"ip": f"{ip}:{porta}" if porta else ip})
        for x in list(todos.values()):
            x.sincronizar()
        try:
            desde = int(q.get("desde", 0))
        except ValueError:
            desde = 0
        with TRAVA:
            log = [x for x in s.log if x[0] > desde] if s else []
        def resumo_inst(n, x):
            t = x.tipo_rapido()
            return {"id": n, "ligado": x.rodando(), "bedrock": x.bedrock, "ocupado": x.ocupado, "uso": x.uso(),
                    "fora": bool(x.fora()), "jogadores": sorted(x.jogadores), "tempo": int(time.time() - x.inicio),
                    "loader": t.get("loader", ""), "versao": t.get("versao", ""), "porta": x.porta()}
        self.responder({"log": log, "onedrive": "onedrive" in str(BASE).lower(),
                        "lista": [resumo_inst(n, x) for n, x in sorted(todos.items())]})

    def do_POST(self):
        if self.path == "/login":
            return self.entrar()
        if not self.autorizado() or self.headers.get("X-Painel") != "1":
            return self.send_error(403)
        rota, q = self.dados()
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
        except ValueError:
            tamanho = -1
        if not 0 <= tamanho <= LIMITES.get(rota[5:], 4096):
            self.close_connection = True
            return self.responder({"erro": "Envio inválido ou grande demais."})
        try:
            self.responder(self.tratar(rota[5:], q, tamanho) or {})
        except Exception as e:
            self.responder({"erro": str(e)})

    def tratar(self, rota, q, tamanho):
        todos = servidores()
        if rota == "criar":
            nome = re.sub(r"[^\w.-]+", "-", q.get("id", "")).strip("-.")
            if not nome or nome in todos or nome.lower() in ("java", "bedrock"):
                return {"erro": "Escolha um nome novo para a instância."}
            tipo, versao = q["tipo"], q.get("versao", "")
            if tipo != "bedrock" and (not q.get("eula") or not re.fullmatch(r"[\w.-]+", versao)):
                return {"erro": "Informe a versão e aceite o EULA."}
            if tipo == "paper" and "@" not in q.get("contato", ""):
                return {"erro": "O Paper exige um e-mail de contato para baixar."}
            (INST / nome).mkdir()
            s = servidores()[nome]
            if tipo == "bedrock":
                (s.pasta / "bedrock.txt").touch()
                s.escrever("Na aba Mods, use 'Baixar / atualizar servidor oficial' ou envie o .zip do Bedrock.")
            else:
                (s.pasta / "eula.txt").write_text("eula=true\n")
                java = q.get("java", "") if q.get("java") in javas() else ""
                (s.pasta / "painel.json").write_text(json.dumps({"java": java}), "utf-8")
                (s.pasta / "tipo.json").write_text(json.dumps({"loader": tipo, "versao": versao}), "utf-8")
                if tipo == "paper":
                    (s.pasta / "paper.txt").touch()
                    (s.pasta / "plugins").mkdir()
                    s.tarefa("Baixando Paper", lambda: s.instalar_paper(versao, q["contato"]))
                else:
                    s.tarefa("Baixando servidor", lambda: s.instalar(tipo, versao))
            return {"id": nome}
        if rota.startswith("lixo_"):
            if rota != "lixo_restaurar" and not self.local():
                return {"erro": "Essa ação só pode ser feita no próprio PC."}
            return acao_lixeira(rota, q.get("item", ""))
        if rota == "todos":
            if q.get("acao") not in ("iniciar", "parar", "avisar"):
                return {"erro": "Ação inválida."}
            if q["acao"] == "avisar" and not q.get("texto", "").strip():
                return {"erro": "Escreva o aviso."}
            for x in todos.values():
                if q["acao"] == "iniciar":
                    x.iniciar(ram_de(x, q.get("ram")))
                elif x.rodando():
                    x.comando("stop" if q["acao"] == "parar" else "say " + q["texto"])
            return
        if rota in ("desligar", "senha", "cf_key", "playit_cfg", "pasta") and not self.local():
            return {"erro": "Essa ação só pode ser feita no próprio PC."}
        if rota == "playit_acao":
            acao = q.get("acao", "")
            if acao == "iniciar":
                PLAYIT.iniciar()
            elif acao == "parar":
                PLAYIT.parar()
            else:
                return {"erro": "Ação inválida."}
            return PLAYIT.status()
        if rota == "playit_cfg":
            novos = {}
            if "addr" in q:
                novos["playit_addr"] = q["addr"].strip()
            if "java" in q:
                novos["playit_java"] = q["java"].strip()
            if "bedrock" in q:
                novos["playit_bedrock"] = q["bedrock"].strip()
            if "exe" in q:
                exe = q["exe"].strip().strip('"')
                if exe:
                    p = Path(exe)
                    if not p.is_file() or p.name.lower() not in ("playit.exe", "playit"):
                        return {"erro": "Informe o caminho completo para o arquivo playit.exe (ou deixe em branco)."}
                novos["playit_exe"] = exe
            salvar_ajustes(novos)
            return PLAYIT.status()
        if rota == "cf_key":
            chave = self.rfile.read(tamanho).decode("utf-8", "replace").strip()
            salvar_ajustes({"cf_key": chave})
            return {"ok": 1, "cf_configurada": bool(chave)}
        if rota == "senha":
            senha = self.rfile.read(tamanho).decode("utf-8", "replace")
            if not senha:
                SEGREDO.unlink(missing_ok=True)
            elif len(senha) < 8:
                return {"erro": "Use pelo menos 8 caracteres."}
            else:
                sal = secrets.token_hex(16)
                SEGREDO.write_text(json.dumps({"sal": sal, "hash": resumo(senha, sal)}))
            with TRAVA:
                SESSOES.clear()
            return {"ok": 1}
        if rota == "sair":
            cookie = re.search(r"sessao=([\w-]+)", self.headers.get("Cookie", ""))
            with TRAVA:
                SESSOES.pop(cookie[1] if cookie else "", None)
            return {"ok": 1}
        if rota == "desligar":
            threading.Thread(target=self.server.shutdown).start()
            return
        if rota == "pasta_packs":
            if not self.local():
                return {"erro": "Essa ação só pode ser feita no próprio PC."}
            pasta = q.get("p", "").strip().strip('"')
            if pasta and not Path(pasta).is_dir():
                return {"erro": "Pasta não encontrada."}
            salvar_ajustes({"pasta_packs": pasta})
            return {"ok": 1}
        s = todos.get(q.get("id"))
        ocupada = s and rota in ("apagar_mod", "mod", "atualizar_mod", "addon_toggle", "apagar_addon",
                                 "restaurar", "props", "arquivo", "link", "bedrock",
                                 "excluir", "renomear", "importar_enviar", "usar_pack",
                                 "importar", "desfazer", "arq_salvar", "arq_enviar", "arq_renomear", "arq_apagar", "arq_pasta") and (s.rodando() or s.fora() or s.ocupado)
        if s is None or ocupada:
            self.close_connection = True
            return {"erro": "Instância não encontrada." if s is None else "Pare o servidor e espere as tarefas terminarem."}
        if rota in ("excluir", "renomear"):
            if s.fora() or s.rodando() or s.ocupado:
                return {"erro": "Pare o servidor e espere as tarefas terminarem."}
            if rota == "excluir":
                lixeira(s.pasta)
                return {"ok": 1}
            novo = re.sub(r"[^\w.-]+", "-", q.get("novo", "")).strip("-.")
            if not novo or novo in todos or novo.lower() in ("java", "bedrock"):
                return {"erro": "Escolha outro nome."}
            if s.bedrock:
                (s.pasta / "bedrock.txt").touch()
            antigos = s.backups()
            s.pasta.rename(INST / novo)
            for b in antigos:
                (BASE / "backups" / b).rename(BASE / "backups" / (novo + b[len(s.nome):]))
            return {"id": novo}
        if rota in ("importar_enviar", "arq_enviar"):
            destino = importar.envio(s) if rota == "importar_enviar" else arquivos.gravavel(s, q.get("p"))
            if rota == "arq_enviar" and destino.exists():
                self.close_connection = True
                return {"erro": "Já existe um arquivo com esse nome."}
            temp = destino.with_name(destino.name + ".enviando")
            try:
                with open(temp, "wb") as f:
                    while tamanho > 0:
                        parte = self.rfile.read(min(tamanho, 1 << 20))
                        if not parte:
                            raise OSError("envio interrompido")
                        f.write(parte)
                        tamanho -= len(parte)
                temp.replace(destino)
            finally:
                temp.unlink(missing_ok=True)
            return
        if rota == "arq_salvar":
            return arquivos.salvar(s, q.get("p"), self.rfile.read(tamanho))
        if rota == "arq_pasta":
            return arquivos.nova_pasta(s, q.get("p"))
        if rota == "arq_renomear":
            return arquivos.renomear(s, q.get("p"), q.get("novo", ""))
        if rota == "arq_apagar":
            return arquivos.apagar(s, q.get("p"))
        if rota == "usar_pack":
            return importar.usar_pack(s, q.get("p", ""))
        if rota == "importar":
            importar.analisar(s)
            s.tarefa("Importando mods", lambda: importar.instalar(s))
            return
        if rota == "desfazer":
            return importar.desfazer(s)
        if rota == "bedrock":
            if not s.bedrock or s.fora():
                return {"erro": "Feche o servidor Bedrock antes."}
            s.tarefa("Atualizando Bedrock", lambda: baixar_bedrock(s))
            return
        if rota == "instalar_mod":
            fonte = q.get("fonte", "modrinth")
            if fonte == "curseforge":
                s.tarefa("Instalando do CurseForge", lambda: instalar_cf(s, q["projeto"], q["loader"], q["versao"], set()))
            else:
                s.tarefa("Instalando mod", lambda: instalar_mod(s, q["projeto"], q["loader"], q["versao"], set()))
            return
        if rota == "link":
            url = self.rfile.read(min(tamanho, 2000)).decode("utf-8", "replace").strip()
            if s.fora():
                return {"erro": "Feche o servidor antes."}
            s.tarefa("Instalando pelo link", lambda: instalar_link(s, url, q["loader"], q["versao"]))
            return
        if rota == "forcar":
            s.forcar()
        elif rota == "opcoes":
            novas = {**s.opcoes(), **{k: q[k] for k in ("java", "auto", "auto_restart", "hora", "ram", "flags") if k in q}}
            if q.get("ram"):
                if not q["ram"].isdigit() or not 1 <= int(q["ram"]) <= 64:
                    return {"erro": "A RAM deve ser um número inteiro de 1 a 64."}
            if novas.get("flags", "padrao") not in ("padrao", "aikar", "zgc"):
                novas["flags"] = "padrao"
            if novas.get("java") not in javas():
                novas["java"] = ""
            (s.pasta / "painel.json").write_text(json.dumps(novas), "utf-8")
        elif rota == "addon_toggle":
            s.alternar_addon(q.get("tipo", ""), q.get("uuid", ""))
        elif rota == "apagar_addon":
            s.apagar_addon(q.get("tipo", ""), q.get("uuid", ""))
        elif rota == "atualizar_mod":
            s.tarefa("Atualizando mod", lambda: s.atualizar_mod(q.get("atual", ""), q.get("url", ""), q.get("novo", "")))
        elif rota == "jogador_remover":
            if s.rodando() or s.fora():
                return {"erro": "Use o comando do console com o servidor ligado."}
            s.remover_jogador_offline(q.get("lista", ""), q.get("nome", ""))
        elif rota == "apagar_mod":
            if s.rodando():
                return {"erro": "Pare o servidor antes de mudar os mods."}
            if ".jar" not in Path(q["nome"]).name:
                return {"erro": "Arquivo inválido."}
            lixeira(s.extras() / Path(q["nome"]).name)
        elif rota == "apagar_backup":
            if q["nome"] not in s.backups():
                return {"erro": "Backup não encontrado."}
            lixeira(BASE / "backups" / q["nome"])
        elif rota == "iniciar":
            s.iniciar(ram_de(s, q.get("ram")))
        elif rota == "parar" and s.rodando():
            s.comando("stop")
        elif rota == "reiniciar":
            ram = ram_de(s, q.get("ram"))
            if s.rodando():
                s.comando("!reiniciar")
            else:
                s.iniciar(ram)
        elif rota == "pasta" and hasattr(os, "startfile"):
            os.startfile(s.pasta)
        elif rota == "comando":
            s.comando(q["texto"])
        elif rota == "restaurar":
            s.restaurar(q["nome"])
        elif rota == "mod":
            if s.rodando():
                return {"erro": "Pare o servidor antes de mudar os mods."}
            mod = s.extras() / Path(q["nome"]).name
            if ".jar" not in mod.name:
                return {"erro": "Arquivo inválido."}
            mod.rename(mod.with_name(mod.name.removesuffix(".disabled") if mod.name.endswith(".disabled") else mod.name + ".disabled"))
        elif rota == "backup":
            s.backup()
        elif rota == "props":
            if s.rodando():
                return {"erro": "Pare o servidor antes de salvar."}
            arq = s.pasta / "server.properties"
            if arq.exists():
                shutil.copy(arq, s.pasta / "server.properties.bak")
            arq.write_bytes(self.rfile.read(tamanho))
        elif rota == "arquivo":
            nome = Path(q["nome"]).name
            pacote = s.bedrock and nome.lower().endswith((".mcpack", ".mcaddon"))
            ok = pacote or nome.endswith(".zip" if s.bedrock else ".jar")
            if not ok or s.rodando() or s.ocupado or (s.bedrock and not pacote and (s.pasta / "bedrock_server.exe").exists()):
                self.close_connection = True
                return {"erro": "Pare o servidor e confira o arquivo (Bedrock já instalado não é sobrescrito)."}
            destino = (s.pasta if s.bedrock else s.extras()) / nome
            destino.parent.mkdir(exist_ok=True)
            with open(destino, "wb") as f:
                while tamanho > 0:
                    parte = self.rfile.read(min(tamanho, 1 << 20))
                    if not parte:
                        raise OSError("envio interrompido")
                    f.write(parte)
                    tamanho -= len(parte)
            if pacote:
                s.tarefa("Instalando add-on", lambda: s.addon(destino))
            elif s.bedrock:
                def extrair():
                    with zipfile.ZipFile(destino) as z:
                        extrair_zip_seguro(z, s.pasta, max_arquivos=50_000)
                    destino.unlink()
                s.tarefa("Instalando Bedrock", extrair)
            else:
                conferir_nome(s, nome)
                s.escrever(f"Mod adicionado: {nome}")
