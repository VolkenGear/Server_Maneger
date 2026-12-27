import collections, hashlib, io, json, os, re, shutil, subprocess, sys, threading, time, zipfile
from pathlib import Path
from urllib.parse import urlparse
from .base import BASE, INST, SERVIDORES, TRAVA, psutil
from .mods import MODRINTH, filtro_loaders
from .util import baixar, baixar_java, detectar, dir_bytes, extrair_zip_seguro, java_necessario, jvm_flags, postar_json, ram_de, runtime
from .lixeira import lixeira


class Servidor:
    def __init__(self, nome, pasta):
        self.nome, self.pasta = nome, pasta
        self.proc, self.ocupado = None, ""
        self.log = collections.deque(maxlen=600)
        self.n = 0
        self.jogadores, self.inicio, self.reinicio = set(), 0, None
        self._tipo_cache = (0, {})

    @property
    def bedrock(self):
        return self.pasta == BASE / "bedrock" or any((self.pasta / n).exists() for n in ("bedrock.txt", "bedrock_server.exe"))

    def escrever(self, texto):
        with TRAVA:
            self.n += 1
            self.log.append((self.n, texto.rstrip()))

    def props(self):
        arq = self.pasta / "server.properties"
        texto = arq.read_text("utf-8", "replace") if arq.exists() else ""
        return dict(l.split("=", 1) for l in texto.splitlines() if "=" in l and l[0] != "#")

    def ler(self, saida):
        proc = self.proc
        for linha in saida:
            if self.bedrock:
                m = re.search(r"Player (connected|disconnected): (.+?), xuid", linha)
            else:
                m = re.search(r"INFO\]: (\w+) (joined|left) the game", linha)
            if m:
                acao, nome = (m[1], m[2]) if self.bedrock else (m[2], m[1])
                (self.jogadores.add if acao in ("connected", "joined") else self.jogadores.discard)(nome)
            self.escrever(linha)
        proc.wait()
        if self.proc is not proc:
            return
        self.jogadores.clear()
        if self.reinicio:
            ram, self.reinicio = self.reinicio, None
            self.iniciar(ram)

    def rodando(self):
        return self.proc is not None and self.proc.poll() is None

    def uso(self):
        if not psutil or not self.rodando():
            return None
        try:
            if getattr(self, "medidor", None) is None or self.medidor.pid != self.proc.pid:
                self.medidor = psutil.Process(self.proc.pid)
            cpu = self.medidor.cpu_percent() / psutil.cpu_count()
            return [round(self.medidor.memory_info().rss / 2**30, 1), round(cpu)]
        except psutil.Error:
            return None

    def extras(self):
        return self.pasta / ("plugins" if (self.pasta / "paper.txt").exists() else "mods")

    def opcoes(self):
        try:
            return json.loads((self.pasta / "painel.json").read_text("utf-8"))
        except (OSError, ValueError):
            return {}

    def java(self):
        escolhido = self.opcoes().get("java")
        if escolhido:
            return escolhido
        numero = java_necessario(detectar(self).get("versao"))
        return (numero and runtime(numero)) or "java"

    def java_faltando(self):
        """Número do Java a baixar no modo automático, ou None."""
        if self.bedrock or os.name != "nt" or self.opcoes().get("java"):
            return None
        numero = java_necessario(detectar(self).get("versao"))
        return numero if numero and not runtime(numero) else None

    def garantir_java(self):
        numero = self.java_faltando()
        if numero:
            baixar_java(numero, self.escrever)

    def copiar_mundo(self, sufixo=""):
        destino = BASE / "backups" / f"{self.nome}_{time.strftime('%Y-%m-%d_%H-%M-%S')}{sufixo}"
        destino.parent.mkdir(exist_ok=True)
        shutil.make_archive(str(destino), "zip", self.mundo())
        for velho in [b for b in self.backups() if b.endswith("_auto.zip")][10:]:
            (BASE / "backups" / velho).unlink()

    def addon(self, arquivo):
        achados = []

        limite = 200 << 20

        def ler(z, nivel=1):
            if nivel > 3:
                raise ValueError("add-on com zips aninhados demais")
            for info in z.infolist():
                n = info.filename
                if n.lower().endswith((".mcpack", ".zip")):
                    with z.open(info) as f:
                        dados = f.read(limite + 1)
                    if len(dados) > limite:
                        raise ValueError("pacote interno grande demais")
                    with zipfile.ZipFile(io.BytesIO(dados)) as dentro:
                        ler(dentro, nivel + 1)
                elif n.split("/")[-1] == "manifest.json":
                    raiz = n[:-len("manifest.json")]
                    dados = json.loads(z.read(info).decode("utf-8-sig"))
                    uid = re.sub(r"[^\w-]", "", dados["header"]["uuid"])
                    if not uid:
                        raise ValueError("manifest sem identificador")
                    recurso = any(m.get("type") == "resources" for m in dados.get("modules", []))
                    tipo = "resource" if recurso else "behavior"
                    membros = [(i, i.filename[len(raiz):]) for i in z.infolist()
                               if i.filename.startswith(raiz) and not i.is_dir()]
                    extrair_zip_seguro(z, self.pasta / f"{tipo}_packs" / uid, membros)
                    achados.append((tipo, uid, dados["header"]["version"]))

        with zipfile.ZipFile(arquivo) as z:
            ler(z)
        if not achados:
            raise ValueError("nenhum manifest.json encontrado no add-on")
        mundo = self.mundo() / self.props().get("level-name", "Bedrock level")
        mundo.mkdir(parents=True, exist_ok=True)
        for tipo, uid, versao in achados:
            lista = mundo / f"world_{tipo}_packs.json"
            atual = json.loads(lista.read_text("utf-8")) if lista.exists() else []
            atual = [x for x in atual if x["pack_id"] != uid] + [{"pack_id": uid, "version": versao}]
            lista.write_text(json.dumps(atual, indent=2), "utf-8")
        arquivo.unlink()

    def tarefa(self, texto, funcao, depois=None):
        if self.ocupado or self.rodando():
            return self.escrever("Pare o servidor e espere a tarefa atual terminar.")
        self.ocupado = texto
        self.escrever(texto + "...")

        def fazer():
            certo = False
            try:
                funcao()
                self.escrever(texto + ": concluído.")
                certo = True
            except Exception as e:
                self.escrever(f"ERRO em {texto}: {e}")
            finally:
                self.ocupado = ""
            if certo and depois:
                depois()
        threading.Thread(target=fazer).start()

    def rodar_instalador(self, url, *args):
        jar = self.pasta / "instalador.jar"
        baixar(url, jar)
        p = subprocess.Popen([self.java(), "-jar", jar.name, *args], cwd=self.pasta,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for linha in p.stdout:
            self.escrever(linha)
        if p.wait():
            raise RuntimeError("o instalador falhou (veja o console)")
        jar.unlink()

    def inicializacao(self):
        """Argumentos do Java de acordo com o que está instalado na pasta."""
        nome = "win_args.txt" if os.name == "nt" else "unix_args.txt"
        args = next(self.pasta.glob("libraries/net/*/*/*/" + nome), None)
        if args:
            return ["@" + args.relative_to(self.pasta).as_posix()]
        for padrao in ("forge-*-shim.jar", "quilt-server-launch.jar", "server.jar"):
            jar = next(self.pasta.glob(padrao), None)
            if jar:
                return ["-jar", jar.name]

    def instalar_paper(self, versao, contato):
        self.garantir_java()
        agente = f"PainelMinecraft/1.0 ({contato})"
        builds = baixar(f"https://fill.papermc.io/v3/projects/paper/versions/{versao}/builds", agente=agente)
        bom = next((b for b in builds if b["channel"] in ("STABLE", "RECOMMENDED")), None)
        if not bom:
            raise ValueError("ainda não há Paper estável para essa versão")
        baixar(bom["downloads"]["server:default"]["url"], self.pasta / "server.jar", agente)

    def instalar(self, tipo, versao):
        self.garantir_java()
        jar = self.pasta / "server.jar"
        if tipo != "vanilla":
            (self.pasta / "mods").mkdir(exist_ok=True)
        if tipo == "neoforge":
            repo = "https://maven.neoforged.net/"
            todas = baixar(repo + "api/maven/versions/releases/net/neoforged/neoforge")["versions"]
            partes = versao.split(".")
            if partes[0] == "1":  # ex.: 1.21.1 vira 21.1.
                prefixo = f"{partes[1]}.{partes[2] if len(partes) > 2 else 0}."
            else:  # ex.: 26.4 vira 26.4.0.
                prefixo = ".".join((partes + ["0"])[:3]) + "."
            servem = [v for v in todas if v.startswith(prefixo)]
            if not servem:
                raise ValueError("não há NeoForge para essa versão")
            v = ([x for x in servem if "beta" not in x] or servem)[-1]
            self.rodar_instalador(f"{repo}releases/net/neoforged/neoforge/{v}/neoforge-{v}-installer.jar", "--installServer")
        elif tipo == "forge":
            repo = "https://maven.minecraftforge.net/net/minecraftforge/forge/"
            promo = baixar("https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json")["promos"]
            build = promo.get(versao + "-recommended") or promo.get(versao + "-latest")
            if not build:
                raise ValueError("não há Forge para essa versão")
            v = f"{versao}-{build}"
            self.rodar_instalador(f"{repo}{v}/forge-{v}-installer.jar", "--installServer")
        elif tipo == "quilt":
            url = baixar("https://meta.quiltmc.org/v3/versions/installer")[0]["url"]
            self.rodar_instalador(url, "install", "server", versao, "--download-server", "--install-dir=.")
        elif tipo == "fabric":
            meta = "https://meta.fabricmc.net/v2/versions/"
            loader = baixar(f"{meta}loader/{versao}")[0]["loader"]["version"]
            inst = baixar(meta + "installer")[0]["version"]
            baixar(f"{meta}loader/{versao}/{loader}/{inst}/server/jar", jar)
        else:
            lista = baixar("https://piston-meta.mojang.com/mc/game/version_manifest_v2.json")
            url = next((v["url"] for v in lista["versions"] if v["id"] == versao), None)
            if not url:
                raise ValueError("versão não encontrada")
            baixar(baixar(url)["downloads"]["server"]["url"], jar)

    def porta(self):
        return self.props().get("server-port", "19132" if self.bedrock else "25565")

    def tipo_rapido(self):
        if self.bedrock:
            return {}
        agora = time.time()
        if agora - self._tipo_cache[0] > 10:
            self._tipo_cache = (agora, detectar(self))
        return self._tipo_cache[1]

    def _ler_json(self, arq, padrao):
        try:
            return json.loads(arq.read_text("utf-8-sig"))
        except (OSError, ValueError):
            return padrao

    def _mundo_bedrock(self):
        return self.mundo() / self.props().get("level-name", "Bedrock level")

    def addons(self):
        if not self.bedrock:
            return []
        mundo = self._mundo_bedrock()
        ativos = {}
        for tipo in ("behavior", "resource"):
            lista = self._ler_json(mundo / f"world_{tipo}_packs.json", [])
            ativos[tipo] = {x.get("pack_id"): x.get("version") for x in lista if isinstance(x, dict)}
        itens = []
        ignorados = ("vanilla", "chemistry", "experimental", "editor", "server_ui", "test_")
        for tipo in ("behavior", "resource"):
            raiz = self.pasta / f"{tipo}_packs"
            if not raiz.is_dir():
                continue
            for p in sorted(raiz.iterdir()):
                if not p.is_dir() or p.name.lower().startswith(ignorados):
                    continue
                mf = p / "manifest.json"
                if not mf.is_file():
                    continue
                dados = self._ler_json(mf, {})
                hdr = dados.get("header") or {}
                uid = hdr.get("uuid")
                if not uid:
                    continue
                ver = hdr.get("version")
                ver_txt = ".".join(str(x) for x in ver) if isinstance(ver, list) else str(ver or "?")
                itens.append({
                    "pasta": p.name, "tipo": tipo, "uuid": uid,
                    "nome": hdr.get("name") or p.name, "versao": ver_txt,
                    "ver_raw": ver if isinstance(ver, list) else [1, 0, 0],
                    "ativo": uid in ativos[tipo],
                })
        return itens

    def alternar_addon(self, tipo, uid):
        if tipo not in ("behavior", "resource"):
            raise ValueError("Tipo de add-on inválido.")
        achado = next((a for a in self.addons() if a["tipo"] == tipo and a["uuid"] == uid), None)
        if not achado:
            raise ValueError("Add-on não encontrado.")
        mundo = self._mundo_bedrock()
        mundo.mkdir(parents=True, exist_ok=True)
        arq = mundo / f"world_{tipo}_packs.json"
        atual = [x for x in self._ler_json(arq, []) if isinstance(x, dict) and x.get("pack_id") != uid]
        if not achado["ativo"]:
            atual.append({"pack_id": uid, "version": achado["ver_raw"]})
        arq.write_text(json.dumps(atual, indent=2), "utf-8")

    def apagar_addon(self, tipo, uid):
        if tipo not in ("behavior", "resource"):
            raise ValueError("Tipo de add-on inválido.")
        achado = next((a for a in self.addons() if a["tipo"] == tipo and a["uuid"] == uid), None)
        if not achado:
            raise ValueError("Add-on não encontrado.")
        mundo = self._mundo_bedrock()
        arq = mundo / f"world_{tipo}_packs.json"
        if arq.exists():
            atual = [x for x in self._ler_json(arq, []) if isinstance(x, dict) and x.get("pack_id") != uid]
            arq.write_text(json.dumps(atual, indent=2), "utf-8")
        alvo = self.pasta / f"{tipo}_packs" / achado["pasta"]
        if alvo.exists() and alvo.resolve().is_relative_to((self.pasta / f"{tipo}_packs").resolve()):
            lixeira(alvo)

    def jogadores_listas(self):
        def nomes(arq, campo="name"):
            dados = self._ler_json(self.pasta / arq, [])
            return [x for x in dados if isinstance(x, dict) and x.get(campo)]
        if self.bedrock:
            return {
                "whitelist": sorted(x["name"] for x in nomes("allowlist.json")),
                "ops": sorted(x.get("xuid", "") for x in nomes("permissions.json", "xuid") if x.get("permission") == "operator"),
                "banidos": [],
            }
        return {
            "whitelist": sorted(x["name"] for x in nomes("whitelist.json")),
            "ops": sorted(x["name"] for x in nomes("ops.json")),
            "banidos": sorted(x["name"] for x in nomes("banned-players.json")),
        }

    def remover_jogador_offline(self, lista, nome):
        mapa = {"whitelist": "allowlist.json" if self.bedrock else "whitelist.json",
                "ops": "ops.json", "banidos": "banned-players.json"}
        if lista not in mapa or (self.bedrock and lista != "whitelist"):
            raise ValueError("Inicie o servidor para alterar esta lista.")
        arq = self.pasta / mapa[lista]
        dados = [x for x in self._ler_json(arq, []) if isinstance(x, dict) and x.get("name", "").lower() != nome.lower()]
        arq.write_text(json.dumps(dados, indent=2), "utf-8")

    def crashes(self):
        pasta = self.pasta / "crash-reports"
        if not pasta.is_dir():
            return []
        arqs = sorted((f for f in pasta.glob("*.txt") if f.is_file()), key=lambda f: f.stat().st_mtime, reverse=True)
        return [{"nome": f.name, "bytes": f.stat().st_size,
                 "data": time.strftime("%d/%m/%Y %H:%M", time.localtime(f.stat().st_mtime))} for f in arqs[:30]]

    def ler_crash(self, nome):
        pasta = (self.pasta / "crash-reports").resolve()
        if not nome or "/" in nome or "\\" in nome or ".." in nome or not nome.endswith(".txt"):
            raise ValueError("Relatório inválido.")
        alvo = (pasta / nome).resolve()
        if not alvo.is_relative_to(pasta) or not alvo.is_file():
            raise ValueError("Relatório não encontrado.")
        with open(alvo, encoding="utf-8", errors="replace") as f:
            return f.read(256 * 1024)

    def verificar_atualizacoes(self):
        if self.bedrock:
            return []
        info = detectar(self)
        loader, versao = info.get("loader"), info.get("versao")
        if not loader or not versao or loader == "vanilla":
            raise ValueError("Informe carregador e versão na aba Mods primeiro.")
        pasta = self.extras()
        if not pasta.is_dir():
            return []
        mapa = {}
        for f in pasta.glob("*.jar"):
            h = hashlib.sha1()
            with open(f, "rb") as fp:
                while parte := fp.read(1 << 20):
                    h.update(parte)
            mapa[h.hexdigest()] = f.name
        if not mapa:
            return []
        dados = postar_json(MODRINTH + "version_files/update", {
            "hashes": list(mapa), "algorithm": "sha1",
            "loaders": filtro_loaders(loader), "game_versions": [versao],
        })
        saida = []
        for h, ver in dados.items():
            atual = mapa.get(h)
            arqs = ver.get("files") or []
            arq = next((x for x in arqs if x.get("primary")), arqs[0] if arqs else None)
            if not atual or not arq:
                continue
            novo_nome = Path(arq["filename"]).name
            if novo_nome != atual and novo_nome.endswith(".jar"):
                saida.append({
                    "atual": atual, "novo": novo_nome,
                    "versao": ver.get("version_number") or ver.get("name") or "?",
                    "url": arq["url"],
                })
        return sorted(saida, key=lambda x: x["atual"].lower())

    def atualizar_mod(self, atual, url, novo):
        if self.bedrock:
            raise ValueError("Apenas para servidores Java.")
        u = urlparse(url)
        if u.scheme != "https" or u.hostname not in ("cdn.modrinth.com", "modrinth.com"):
            raise ValueError("Link de atualização inválido.")
        pasta = self.extras()
        alvo_atual = pasta / Path(atual).name
        nome_novo = Path(novo).name
        if not alvo_atual.is_file() or not nome_novo.endswith(".jar"):
            raise ValueError("Arquivo inválido.")
        temp = pasta / (nome_novo + ".novo")
        baixar(url, temp)
        lixeira(alvo_atual)
        temp.replace(pasta / nome_novo)
        self.escrever(f"Mod atualizado: {atual} → {nome_novo}")

    def uso_disco(self):
        bkp_dir = BASE / "backups"
        bkp = sum((bkp_dir / b).stat().st_size for b in self.backups() if (bkp_dir / b).is_file()) if bkp_dir.is_dir() else 0
        extras = (dir_bytes(self.pasta / "behavior_packs") + dir_bytes(self.pasta / "resource_packs")) if self.bedrock else dir_bytes(self.extras())
        return {"mundo": dir_bytes(self.mundo()), "extras": extras, "backups": bkp}

    def backup(self):
        destino = BASE / "backups" / f"{self.nome}_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
        mundo = self.mundo()
        if not mundo.is_dir():
            return self.escrever("Ainda não há mundo para copiar.")
        destino.parent.mkdir(exist_ok=True)
        if self.rodando():
            if self.bedrock:
                return self.escrever("Pare o servidor Bedrock antes de fazer backup.")
            if self.ocupado:
                return self.escrever("Espere a tarefa atual terminar.")
            self.ocupado = "Backup a quente"
            self.escrever("Backup a quente: salvando mundo...")

            def fazer_quente():
                try:
                    self.comando("save-off")
                    self.comando("save-all flush")
                    time.sleep(2.5)
                    shutil.make_archive(str(destino), "zip", mundo)
                    self.escrever("Backup a quente: concluído.")
                except Exception as e:
                    self.escrever(f"ERRO no backup a quente: {e}")
                finally:
                    if self.rodando():
                        self.comando("save-on")
                    self.ocupado = ""
            threading.Thread(target=fazer_quente, daemon=True).start()
            return
        self.tarefa("Backup", lambda: shutil.make_archive(str(destino), "zip", mundo))

    def iniciar(self, ram, copiar=True):
        if self.rodando() or self.ocupado:
            return
        for x in list(SERVIDORES.values()):
            if x is not self and x.rodando() and x.bedrock == self.bedrock and x.porta() == self.porta():
                return self.escrever(f"ERRO: a porta {self.porta()} já está em uso por '{x.nome}'. Mude a porta nas Configurações.")
        if copiar and self.opcoes().get("auto") and self.mundo().is_dir():
            return self.tarefa("Backup automático", lambda: self.copiar_mundo("_auto"),
                               lambda: self.iniciar(ram, False))
        if self.bedrock:
            exe = self.pasta / "bedrock_server.exe"
            cmd = [str(exe)] if exe.is_file() else None
        else:
            inicio = self.inicializacao()
            java_cmd = self.java()
            flags = jvm_flags(self.opcoes().get("flags", "padrao"), ram, java_cmd)
            cmd = [java_cmd, *flags, *inicio, "nogui"] if inicio else None
        if not cmd:
            return self.escrever("Os arquivos do servidor não foram encontrados nesta instância.")
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=self.pasta, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as e:
            return self.escrever(f"ERRO ao iniciar: {e}")
        self.inicio = time.time()
        self.jogadores.clear()
        threading.Thread(target=self.ler, args=(self.proc.stdout,), daemon=True).start()

    def comando(self, texto):
        if not self.rodando():
            return self.escrever("O servidor está desligado.")
        self.proc.stdin.write(texto.replace("\n", " ") + "\n")
        self.proc.stdin.flush()
        self.escrever("> " + texto)

    def mundo(self):
        return self.pasta / ("worlds" if self.bedrock else self.props().get("level-name", "world"))

    def backups(self):
        padrao = re.escape(self.nome) + r"_\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d(_auto)?\.zip"
        return sorted((f.name for f in (BASE / "backups").glob("*.zip") if re.fullmatch(padrao, f.name)), reverse=True)

    def restaurar(self, nome):
        if nome not in self.backups():
            raise ValueError("backup não encontrado")

        def fazer():
            mundo = self.mundo()
            novo = mundo.with_name(mundo.name + ".novo-" + str(int(time.time())))
            with zipfile.ZipFile(BASE / "backups" / nome) as z:
                extrair_zip_seguro(z, novo, max_arquivos=200_000, max_bytes=20 * 1024**3)
            if mundo.exists():
                mundo.rename(mundo.with_name(mundo.name + ".anterior-" + str(int(time.time()))))
            novo.rename(mundo)
        self.tarefa("Restaurando backup", fazer)


DICAS = (
    ("Incompatible mods found", "há um mod para outra versão ou outro carregador. Desative-o na aba Mods."),
    ("DirectoryLock|bloqueou parte do arquivo", "os arquivos estão em uso: há outro servidor aberto nesta pasta."),
    ("FAILED TO BIND|Address already in use|may be in use", "a porta está ocupada. Mude a porta nas Configurações."),
    ("UnsupportedClassVersionError", "o Java é antigo para esta versão. Escolha outro na Visão geral."),
    ("agree to the EULA", "aceite o EULA: troque para eula=true no arquivo eula.txt."),
    ("OutOfMemoryError|Could not reserve enough", "falta memória. Ajuste a RAM do Java."),
)


def guardiao(pasta, ram):
    """Processo em segundo plano que cuida de um servidor, com o painel aberto ou não."""
    pasta = Path(pasta)
    s = Servidor("bedrock" if pasta == BASE / "bedrock" else pasta.name, pasta)
    saida = open(pasta / "painel_console.log", "w", encoding="utf-8")
    fila = pasta / "painel_cmd"
    fila.mkdir(exist_ok=True)
    for velho in fila.glob("*.txt"):
        velho.unlink()
    anotar = s.escrever

    def escrever(texto):
        anotar(texto)
        saida.write(texto.rstrip() + "\n")
        for padrao, dica in DICAS:
            if re.search(padrao, texto):
                saida.write(f"DICA: {dica}\n")
                break
        saida.flush()
    s.escrever = escrever
    ativo = [True]
    sessao_id = str(time.time_ns())

    def estado():
        while ativo[0]:
            dados = {"ts": time.time(), "sessao_id": sessao_id, "pid": s.proc.pid if s.rodando() else 0,
                     "inicio": s.inicio, "jogadores": sorted(s.jogadores)}
            try:
                (pasta / "painel_estado.tmp").write_text(json.dumps(dados), "utf-8")
                (pasta / "painel_estado.tmp").replace(pasta / "painel_estado.json")
            except OSError:
                pass
            time.sleep(1)
    batida = threading.Thread(target=estado)
    batida.start()

    def ligar():
        if s.opcoes().get("auto") and s.mundo().is_dir():
            escrever("Fazendo backup automático...")
            try:
                s.copiar_mundo("_auto")
            except Exception as e:
                escrever(f"ERRO no backup: {e}")
        s.iniciar(ram_de(s, ram), copiar=False)

    try:
        ligar()
        feito, reiniciar_em, pediu_parar, quedas = "", 0, False, []
        while True:
            if not s.rodando():
                if pediu_parar or not s.opcoes().get("auto_restart"):
                    break
                agora_ts = time.time()
                quedas = [t for t in quedas if agora_ts - t < 600]
                if len(quedas) >= 3:
                    escrever("ERRO: o servidor caiu 3 vezes em 10 minutos; reinício automático pausado.")
                    break
                quedas.append(agora_ts)
                escrever(f"AVISO: o servidor parou inesperadamente. Reiniciando em 5s (tentativa {len(quedas)}/3)...")
                time.sleep(5)
                for arq in sorted(fila.glob("*.txt")):
                    texto = arq.read_text("utf-8")
                    arq.unlink()
                    if texto in ("stop", "!forcar"):
                        pediu_parar = True
                if pediu_parar:
                    break
                ligar()
                if not s.rodando():
                    break
            for arq in sorted(fila.glob("*.txt")):
                texto = arq.read_text("utf-8")
                arq.unlink()
                if texto == "!forcar":
                    pediu_parar = True
                    s.proc.kill()
                elif texto == "!reiniciar":
                    reiniciar_em = time.time()
                    if s.rodando():
                        s.comando("say Reiniciando o servidor...")
                elif s.rodando():
                    if texto == "stop":
                        reiniciar_em = 0
                        pediu_parar = True
                    s.comando(texto)
            agora = time.strftime("%Y-%m-%d %H:%M")
            if s.opcoes().get("hora") == agora[-5:] and feito != agora:
                feito, reiniciar_em = agora, time.time() + 30
                s.comando("say O servidor vai reiniciar em 30 segundos")
            if reiniciar_em and time.time() >= reiniciar_em:
                reiniciar_em = 0
                s.comando("stop")
                try:
                    s.proc.wait(timeout=90)
                except subprocess.TimeoutExpired:
                    escrever("AVISO: o servidor travou ao parar e foi encerrado.")
                    s.proc.kill()
                    s.proc.wait()
                ligar()
            time.sleep(0.5)
    finally:
        ativo[0] = False
        batida.join()
        saida.close()
        s.escrever = anotar
        (pasta / "painel_estado.json").unlink(missing_ok=True)


class Remoto(Servidor):
    """Como o painel enxerga um servidor: pelos arquivos do guardião."""
    def __init__(self, nome, pasta):
        super().__init__(nome, pasta)
        self.lido, self.lancado, self.visto, self.externo, self.sessao_id = 0, 0, None, None, None

    def estado(self):
        try:
            dados = json.loads((self.pasta / "painel_estado.json").read_text("utf-8"))
            if time.time() - dados["ts"] < 8:
                self.visto = dados
            else:
                self.visto = None
        except (OSError, ValueError):
            if not (self.pasta / "painel_estado.json").exists():
                self.visto = None
        return self.visto

    def rodando(self):
        return bool(self.estado()) or time.time() - self.lancado < 4

    def sincronizar(self):
        e = self.estado() or {}
        sessao = e.get("sessao_id")
        if sessao and sessao != self.sessao_id:
            self.sessao_id, self.lido = sessao, 0
        self.jogadores, self.inicio = set(e.get("jogadores", [])), e.get("inicio") or time.time()
        arq = self.pasta / "painel_console.log"
        if not arq.exists() or (not sessao and arq.stat().st_mtime < self.lancado - 1):  # log antigo
            return
        if arq.stat().st_size < self.lido:
            self.lido = 0
        with open(arq, "rb") as f:
            f.seek(self.lido)
            novo = f.read()
        corte = novo.rfind(b"\n") + 1
        self.lido += corte
        for linha in novo[:corte].decode("utf-8", "replace").splitlines():
            self.escrever(linha)

    def fora(self):
        """Servidor aberto sem o guardião (por exemplo, deixado por um painel antigo)."""
        if not psutil or self.rodando():
            return None
        if self.externo and self.externo[0] > time.time() - 5:
            return self.externo[1]
        achado = None
        for proc in psutil.process_iter(["name"]):
            if (proc.info["name"] or "").lower().startswith(("java", "bedrock_server")):
                try:
                    if Path(proc.cwd()).resolve() == self.pasta.resolve():
                        achado = proc
                except (psutil.Error, OSError):
                    pass
        self.externo = (time.time(), achado)
        return achado

    def iniciar(self, ram, copiar=True):
        if self.rodando() or self.ocupado:
            return
        if self.fora():
            return self.escrever("Já há um servidor aberto nesta pasta. Use 'Forçar parada' antes.")
        for x in list(SERVIDORES.values()):
            if x is not self and x.rodando() and x.bedrock == self.bedrock and x.porta() == self.porta():
                return self.escrever(f"ERRO: a porta {self.porta()} já está em uso por '{x.nome}'.")
        if self.java_faltando():
            return self.tarefa("Preparando o Java", self.garantir_java, lambda: self.iniciar(ram))
        self.lancado, self.lido = time.time(), 0
        cmd = [sys.executable, *([] if getattr(sys, "frozen", False) else [str(BASE / "painel_web.py")]), "--guardiao", str(self.pasta), str(ram)]
        nada = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.name == "nt":
            flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
            try:  # 0x01000000: não morrer junto com o terminal do VS Code
                subprocess.Popen(cmd, creationflags=flags | 0x01000000, **nada)
            except OSError:
                subprocess.Popen(cmd, creationflags=flags, **nada)
        else:
            subprocess.Popen(cmd, start_new_session=True, **nada)

    def comando(self, texto):
        if not self.estado():
            return self.escrever("O servidor está desligado ou ainda abrindo.")
        base = self.pasta / "painel_cmd" / str(time.time_ns())
        base.with_suffix(".tmp").write_text(texto.replace("\n", " "), "utf-8")
        base.with_suffix(".tmp").replace(base.with_suffix(".txt"))

    def forcar(self):
        externo = self.fora()
        if externo:
            externo.kill()
            self.externo = None
            self.escrever("Servidor externo encerrado.")
        elif self.estado():
            self.comando("!forcar")

    def uso(self):
        pid = (self.estado() or {}).get("pid")
        if not psutil or not pid:
            return None
        try:
            if getattr(self, "medidor", None) is None or self.medidor.pid != pid:
                self.medidor = psutil.Process(pid)
            return [round(self.medidor.memory_info().rss / 2**30, 1),
                    round(self.medidor.cpu_percent() / psutil.cpu_count())]
        except psutil.Error:
            return None


def servidores():
    INST.mkdir(exist_ok=True)
    pastas = {p.name: p for p in INST.iterdir() if p.is_dir()}
    for antiga in ("java", "bedrock"):  # pastas do painel anterior
        if (BASE / antiga).is_dir():
            pastas[antiga] = BASE / antiga
    for nome in [n for n in SERVIDORES if n not in pastas]:
        del SERVIDORES[nome]
    for nome, pasta in pastas.items():
        SERVIDORES.setdefault(nome, Remoto(nome, pasta))
    return SERVIDORES
