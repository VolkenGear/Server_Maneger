"""Importação de mods (.zip, .mrpack, lista), pastas de modpacks e mods só de cliente."""
import hashlib, html, json, os, re, shutil, zipfile
from pathlib import Path
try:
    import tomllib
except ImportError:  # Python anterior ao 3.11
    tomllib = None
from urllib.parse import urlparse
from .base import BASE
from .util import baixar, detectar, ler_ajustes, postar_json, validar
from .mods import MODRINTH, instalar_cf, instalar_link, instalar_mod
from .lixeira import lixeira
from .arquivos import caminho

ENVIOS = BASE / "envios"
PASTAS_OK = ("mods", "config", "defaultconfigs", "kubejs", "scripts")
HOSTS_OK = ("cdn.modrinth.com", "github.com", "raw.githubusercontent.com", "gitlab.com")
MAX_TOTAL = 2 * 1024**3


def envio(s):
    ENVIOS.mkdir(exist_ok=True)
    return ENVIOS / f"{s.nome}.pacote"


def _destino_ok(rel):
    rel = rel.replace("\\", "/")
    return rel.split("/")[0] in PASTAS_OK and not rel.endswith("/")


def _membros_zip(z):
    """(origem no zip, destino na instância). server-overrides vale mais que overrides."""
    achados = {}
    nomes = [i.filename for i in z.infolist() if not i.is_dir()]
    for prefixo in ("", "overrides/", "server-overrides/"):
        for n in nomes:
            if not n.startswith(prefixo):
                continue
            rel = n[len(prefixo):]
            if not prefixo and "/" not in rel and rel.lower().endswith(".jar"):
                rel = "mods/" + rel
            if _destino_ok(rel):
                achados[rel] = n
    return [(origem, rel) for rel, origem in achados.items()]


def _conferir(s, loader, versao):
    atual = detectar(s)
    if loader and atual.get("loader") and loader != atual["loader"] and not (atual["loader"] == "quilt" and loader == "fabric"):
        raise ValueError(f"O pacote é para {loader}, mas a instância é {atual['loader']}.")
    if versao and atual.get("versao") and versao != atual["versao"]:
        raise ValueError(f"O pacote é para o Minecraft {versao}, mas a instância é {atual['versao']}.")


def _linhas_lista(dados):
    texto = dados.decode("utf-8-sig", "replace")
    if "<a " in texto:  # modlist.html do CurseForge
        return [html.unescape(x) for x in re.findall(r'href="(https://[^"]+)"', texto)]
    return [x.strip() for x in texto.splitlines() if x.strip() and not x.startswith("#")]


def analisar(s):
    """Lê o pacote enviado e diz o que seria instalado, sem instalar nada."""
    if s.bedrock or s.extras().name != "mods":
        raise ValueError("A importação vale só para instâncias Java com mods.")
    arq = envio(s)
    if not arq.is_file():
        raise ValueError("Envie o arquivo primeiro.")
    if not zipfile.is_zipfile(arq):
        if arq.stat().st_size > 1 << 20:
            raise ValueError("Formato não reconhecido.")
        itens = _linhas_lista(arq.read_bytes())
        if not itens or len(itens) > 500:
            raise ValueError("A lista deve ter de 1 a 500 mods.")
        return {"tipo": "lista", "itens": itens}
    with zipfile.ZipFile(arq) as z:
        nomes = set(z.namelist())
        itens = [rel for _, rel in _membros_zip(z)]
        if "modrinth.index.json" in nomes:
            idx = json.loads(z.read("modrinth.index.json"))
            dep = idx.get("dependencies", {})
            loader = next((v for k, v in (("fabric-loader", "fabric"), ("quilt-loader", "quilt"),
                                          ("neoforge", "neoforge"), ("forge", "forge")) if k in dep), None)
            _conferir(s, loader, dep.get("minecraft"))
            itens += [f["path"] for f in idx["files"] if f.get("env", {}).get("server") != "unsupported"]
            tipo = "mrpack"
        elif "manifest.json" in nomes:
            m = json.loads(z.read("manifest.json"))
            mc = m.get("minecraft", {})
            loader = next((x["id"].split("-")[0] for x in mc.get("modLoaders", [])), None)
            _conferir(s, loader, mc.get("version"))
            itens += [f"CurseForge: projeto {f['projectID']}" for f in m.get("files", [])]
            tipo = "curseforge"
        else:
            tipo = "zip"
    if not itens:
        raise ValueError("Nenhum mod ou configuração encontrado no zip.")
    return {"tipo": tipo, "itens": itens}


def _arquivos(s):
    achados = set()
    for nome in PASTAS_OK:
        achados |= {f.relative_to(s.pasta).as_posix() for f in (s.pasta / nome).rglob("*") if f.is_file()}
    return achados


def _existe(s, rel):
    alvo = caminho(s, rel)
    return alvo.exists() or alvo.with_name(alvo.name + ".disabled").exists()


def _baixar_mrpack(s, f):
    rel = f["path"].replace("\\", "/")
    if not _destino_ok(rel):
        return s.escrever(f"Ignorado (fora das pastas permitidas): {rel}")
    if _existe(s, rel):
        return s.escrever(f"Já existe, mantido: {rel}")
    url = next((u for u in f["downloads"] if urlparse(u).scheme == "https" and urlparse(u).hostname in HOSTS_OK), None)
    if not url:
        raise ValueError("endereço de download não permitido")
    alvo = caminho(s, rel)
    alvo.parent.mkdir(parents=True, exist_ok=True)
    temp = alvo.with_name(alvo.name + ".baixando")
    baixar(url, temp)
    if hashlib.sha512(temp.read_bytes()).hexdigest() != f["hashes"]["sha512"]:
        temp.unlink()
        raise ValueError("arquivo corrompido")
    temp.replace(alvo)


def _registro(s):
    try:
        dados = json.loads((s.pasta / "ultima_importacao.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return dados if isinstance(dados, dict) else {"novos": dados}


def progresso(s):
    return {**(getattr(s, "progresso", None) or {}), "pode_repetir": envio(s).is_file()}


def instalar(s):
    previa = analisar(s)
    arq, antes, falhas = envio(s), _arquivos(s), []
    marca = arq.stat().st_mtime_ns  # o mesmo pacote numa nova tentativa soma no mesmo "desfazer"
    anteriores = _registro(s)
    anteriores = anteriores.get("novos", []) if anteriores.get("marca") == marca else []
    p = s.progresso = {"feito": 0, "total": 0, "atual": "Copiando arquivos", "falhas": [], "fim": False}
    if previa["tipo"] == "lista":
        p["total"] = len(previa["itens"])

    def falhou(nome, erro):
        falhas.append(nome)
        p["falhas"].append(f"{nome}: {erro}")
        s.escrever(f"Falhou: {nome}: {erro}")

    def tentar(nome, funcao):
        p["atual"] = nome
        try:
            funcao()
        except Exception as e:
            falhou(nome, e)
        p["feito"] += 1

    try:
        tipo = detectar(s)
        loader, versao = tipo.get("loader"), tipo.get("versao")
        if previa["tipo"] in ("lista", "curseforge"):
            validar(loader, versao)
        if previa["tipo"] == "lista":
            for item in previa["itens"]:
                m = re.search(r"/projects/(\d+)", item)
                if m:
                    tentar(item, lambda: instalar_cf(s, m[1], loader, versao, set()))
                elif item.startswith("https://"):
                    if urlparse(item).hostname not in ("modrinth.com", "www.modrinth.com", "curseforge.com", "www.curseforge.com"):
                        falhou(item, "só links do Modrinth ou CurseForge")
                        p["feito"] += 1
                        continue
                    tentar(item, lambda: instalar_link(s, item, loader, versao))
                else:
                    tentar(item, lambda: instalar_mod(s, item, loader, versao, set()))
        else:
            with zipfile.ZipFile(arq) as z:
                total = 0
                for origem, rel in _membros_zip(z):
                    total += z.getinfo(origem).file_size
                    if total > MAX_TOTAL:
                        raise ValueError("o zip é grande demais descompactado")
                    if _existe(s, rel):
                        s.escrever(f"Já existe, mantido: {rel}")
                        continue
                    alvo = caminho(s, rel)
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(origem) as ent, open(alvo, "wb") as sai:
                        shutil.copyfileobj(ent, sai)
                if previa["tipo"] == "mrpack":
                    mods = [f for f in json.loads(z.read("modrinth.index.json"))["files"]
                            if f.get("env", {}).get("server") != "unsupported"]
                    p["total"] = len(mods)
                    for f in mods:
                            tentar(f["path"], lambda: _baixar_mrpack(s, f))
                elif previa["tipo"] == "curseforge":
                    mods = json.loads(z.read("manifest.json"))["files"]
                    p["total"] = len(mods)
                    for f in mods:
                        tentar(f"projeto {f['projectID']}",
                               lambda: instalar_cf(s, f["projectID"], loader, versao, set(), file_id=f["fileID"]))
    except Exception as e:
        p["falhas"].append(str(e))
        raise
    finally:  # registra o que entrou mesmo se falhar no meio, para poder desfazer
        novos = sorted(_arquivos(s) - antes)
        registro = {"marca": marca, "novos": sorted(set(anteriores) | set(novos))}
        (s.pasta / "ultima_importacao.json").write_text(json.dumps(registro), "utf-8")
        p["fim"] = True
    if not falhas:  # com falhas o pacote fica, para tentar de novo
        arq.unlink(missing_ok=True)
    s.escrever(f"Importação: {len(novos)} arquivo(s) novo(s), {len(falhas)} falha(s).")


def desfazer(s):
    registro = s.pasta / "ultima_importacao.json"
    if not registro.is_file():
        raise ValueError("Não há importação para desfazer.")
    for rel in _registro(s).get("novos", []):
        alvo = caminho(s, rel)
        if not alvo.exists():
            alvo = alvo.with_name(alvo.name + ".disabled")
        if alvo.is_file():
            lixeira(alvo)
    registro.unlink()


def mods_de_cliente(s):
    """Mods marcados como só de cliente, pelo próprio .jar ou pelo Modrinth."""
    achados, hashes = {}, {}
    for jar in s.extras().glob("*.jar"):
        hashes[hashlib.sha1(jar.read_bytes()).hexdigest()] = jar.name
        try:
            with zipfile.ZipFile(jar) as z:
                nomes = set(z.namelist())
                if "fabric.mod.json" in nomes:
                    if json.loads(z.read("fabric.mod.json"), strict=False).get("environment") == "client":
                        achados[jar.name] = "o próprio mod se declara de cliente"
                for n in ("META-INF/mods.toml", "META-INF/neoforge.mods.toml"):
                    if tomllib and n in nomes and tomllib.loads(z.read(n).decode("utf-8-sig")).get("clientSideOnly") is True:
                        achados[jar.name] = "o próprio mod se declara de cliente"
        except (OSError, ValueError, zipfile.BadZipFile):
            continue
    aviso = ""
    try:
        if hashes:
            versoes = postar_json(MODRINTH + "version_files", {"hashes": list(hashes), "algorithm": "sha1"})
            ids = sorted({v["project_id"] for v in versoes.values()})
            projetos = baixar(MODRINTH + "projects?ids=" + json.dumps(ids, separators=(",", ":"))) if ids else []
            sem = {p["id"] for p in projetos if p.get("server_side") == "unsupported"}
            for h, v in versoes.items():
                if v["project_id"] in sem:
                    achados.setdefault(hashes[h], "o Modrinth diz que não roda no servidor")
    except OSError:
        aviso = "Sem acesso ao Modrinth: conferi só os dados dentro dos mods."
    return {"mods": [{"nome": n, "motivo": m} for n, m in sorted(achados.items())], "aviso": aviso}


def raizes():
    casa, app = Path.home(), Path(os.environ.get("APPDATA") or Path.home())
    candidatas = [casa / "curseforge/minecraft/Instances", app / "ModrinthApp/profiles",
                  app / "com.modrinth.theseus/profiles", app / "PrismLauncher/instances"]
    escolhida = ler_ajustes().get("pasta_packs")
    if escolhida:
        candidatas.insert(0, Path(escolhida))
    return [p for p in candidatas if p.is_dir()]


def packs():
    achados = []
    for raiz in raizes():
        for x in sorted(raiz.iterdir()):
            pasta_mods = next((p for p in (x / "mods", x / "minecraft/mods", x / ".minecraft/mods") if p.is_dir()), None)
            if x.is_dir() and pasta_mods:
                achados.append({"nome": x.name, "caminho": str(pasta_mods.parent)})
            elif x.is_file() and x.suffix.lower() in (".zip", ".mrpack"):
                achados.append({"nome": x.name, "caminho": str(x)})
        if (raiz / "mods").is_dir():
            achados.append({"nome": raiz.name, "caminho": str(raiz)})
    return achados


def usar_pack(s, origem):
    """Copia um modpack encontrado para o envio; depois segue a prévia normal."""
    if origem not in [p["caminho"] for p in packs()]:
        raise ValueError("Esse modpack não está nas pastas configuradas.")
    origem, destino = Path(origem), envio(s)
    if origem.is_file():
        shutil.copyfile(origem, destino)
        return
    with zipfile.ZipFile(destino, "w") as z:
        for nome in PASTAS_OK:
            for f in (origem / nome).rglob("*"):
                if f.is_file() and not f.is_symlink():
                    z.write(f, f.relative_to(origem).as_posix())
