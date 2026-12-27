import json, os, urllib.error, urllib.request, zipfile
from pathlib import Path
from urllib.parse import unquote, urlencode, urlparse
from .util import baixar, conferir_nome, extrair_zip_seguro, ler_ajustes, validar


MODRINTH = "https://api.modrinth.com/v2/"


CURSEFORGE = "https://api.curseforge.com/v1/"


CF_LOADERS = {"forge": 1, "fabric": 4, "quilt": 5, "neoforge": 6}


def cf_key():
    return (ler_ajustes().get("cf_key") or os.environ.get("CURSEFORGE_API_KEY") or "").strip()


def cf_get(caminho, params=None):
    chave = cf_key()
    if not chave:
        raise ValueError("Configure sua chave da API do CurseForge em Ajustes do painel (console.curseforge.com).")
    url = CURSEFORGE + caminho + ("?" + urlencode(params) if params else "")
    try:
        return baixar(url, headers={"x-api-key": chave, "Accept": "application/json"})
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ValueError("Chave da API do CurseForge inválida ou recusada.")
        raise ValueError(f"CurseForge retornou erro HTTP {e.code}.")


def cf_class_id(loader):
    return 5 if loader == "paper" else 6


def buscar_cf(texto, loader, versao):
    validar(loader, versao)
    params = {
        "gameId": 432, "classId": cf_class_id(loader), "gameVersion": versao,
        "searchFilter": texto, "pageSize": 15, "sortField": 2, "sortOrder": "desc",
    }
    if loader in CF_LOADERS:
        params["modLoaderType"] = CF_LOADERS[loader]
    dados = cf_get("mods/search", params).get("data") or []
    return [{
        "id": str(h["id"]), "nome": h["name"], "resumo": h.get("summary") or "",
        "fonte": "curseforge", "link": (h.get("links") or {}).get("websiteUrl") or "",
    } for h in dados]


def instalar_cf(s, mod_id, loader, versao, feitos, file_id=None):
    validar(loader, versao)
    chave_id = str(mod_id)
    if chave_id in feitos:
        return
    feitos.add(chave_id)
    if file_id:
        escolhido = cf_get(f"mods/{chave_id}/files/{file_id}").get("data")
    else:
        params = {"gameVersion": versao, "pageSize": 25}
        if loader in CF_LOADERS:
            params["modLoaderType"] = CF_LOADERS[loader]
        lista = cf_get(f"mods/{chave_id}/files", params).get("data") or []
        if not lista and loader == "quilt":
            params["modLoaderType"] = CF_LOADERS["fabric"]
            lista = cf_get(f"mods/{chave_id}/files", params).get("data") or []
        if not lista:
            raise ValueError(f"este item não tem arquivo no CurseForge para {loader} {versao}")
        escolhido = next((f for f in lista if f.get("releaseType") == 1), lista[0])
    if not escolhido:
        raise ValueError("arquivo do CurseForge não encontrado")
    nome = Path(escolhido.get("fileName") or "").name
    if not nome.endswith(".jar"):
        raise ValueError("o arquivo do CurseForge não é um .jar")
    dl = escolhido.get("downloadUrl")
    if not dl:
        raise ValueError(f"O autor bloqueou download direto pela API para '{nome}'. Baixe pelo site do CurseForge e arraste o .jar aqui.")
    s.extras().mkdir(exist_ok=True)
    if not (s.extras() / nome).exists():
        baixar(dl, s.extras() / nome)
        s.escrever("Instalado (CurseForge): " + nome)
    for dep in escolhido.get("dependencies") or []:
        if dep.get("relationType") == 3 and dep.get("modId"):
            instalar_cf(s, dep["modId"], loader, versao, feitos)


def resolver_slug_cf(slug, secao, loader):
    classe = 5 if secao in ("bukkit-plugins", "plugins") else 6
    dados = cf_get("mods/search", {"gameId": 432, "classId": classe, "slug": slug}).get("data") or []
    if not dados:
        classe_alt = 6 if classe == 5 else 5
        dados = cf_get("mods/search", {"gameId": 432, "classId": classe_alt, "slug": slug}).get("data") or []
    if not dados:
        raise ValueError(f"Projeto '{slug}' não encontrado no CurseForge.")
    return str(dados[0]["id"])


def filtro_loaders(loader):
    return ["quilt", "fabric"] if loader == "quilt" else [loader]


def buscar_mods(texto, loader, versao):
    validar(loader, versao)
    facetas = [["project_type:" + ("plugin" if loader == "paper" else "mod")],
               [f"categories:{x}" for x in filtro_loaders(loader)], [f"versions:{versao}"],
               ["server_side:required", "server_side:optional"]]
    dados = baixar(MODRINTH + "search?" + urlencode({"query": texto, "limit": 15, "facets": json.dumps(facetas)}))
    return [{"id": h["project_id"], "nome": h["title"], "resumo": h["description"],
             "cliente": h.get("client_side")} for h in dados["hits"]]


def instalar_mod(s, projeto, loader, versao, feitos):
    """Baixa o mod e o que ele exige."""
    validar(loader, versao)
    if projeto in feitos:
        return
    feitos.add(projeto)
    filtro = urlencode({"loaders": json.dumps(filtro_loaders(loader)), "game_versions": json.dumps([versao])})
    lista = baixar(f"{MODRINTH}project/{projeto}/version?{filtro}")
    if not lista:
        raise ValueError(f"um dos mods não tem arquivo para {loader} {versao}")
    escolhido = next((v for v in lista if v["version_type"] == "release"), lista[0])
    arq = next((f for f in escolhido["files"] if f["primary"]), escolhido["files"][0])
    nome = Path(arq["filename"]).name
    if not nome.endswith(".jar"):
        raise ValueError("o arquivo não é um .jar")
    s.extras().mkdir(exist_ok=True)
    if not (s.extras() / nome).exists():
        baixar(arq["url"], s.extras() / nome)
        s.escrever("Instalado: " + nome)
    for dep in escolhido["dependencies"]:
        if dep["dependency_type"] == "required" and dep.get("project_id"):
            instalar_mod(s, dep["project_id"], loader, versao, feitos)


def baixar_bedrock(s):
    agente = "Mozilla/5.0 (PainelMinecraft)"
    links = baixar("https://net-secondary.web.minecraft-services.net/api/v1.0/download/links", agente=agente)
    tipo = "serverBedrockWindows" if os.name == "nt" else "serverBedrockLinux"
    url = next(x["downloadUrl"] for x in links["result"]["links"] if x["downloadType"] == tipo)
    s.escrever("Baixando " + url.rsplit("/", 1)[-1])
    pacote = s.pasta / "bedrock.zip"
    baixar(url, pacote, agente)
    if s.mundo().is_dir():
        s.copiar_mundo()
    manter = ("server.properties", "allowlist.json", "permissions.json")
    with zipfile.ZipFile(pacote) as z:
        membros = [(i, i.filename) for i in z.infolist() if not i.filename.startswith("worlds/")
                   and not (i.filename in manter and (s.pasta / i.filename).exists())]
        extrair_zip_seguro(z, s.pasta, membros, max_arquivos=50_000)
    pacote.unlink()


def instalar_link(s, url, loader, versao):
    u = urlparse(url)
    if u.scheme != "https":
        raise ValueError("use um link que comece com https://")
    partes = [x for x in u.path.split("/") if x]
    if u.hostname in ("modrinth.com", "www.modrinth.com") and len(partes) >= 2 and partes[0] in ("mod", "plugin"):
        if s.bedrock:
            raise ValueError("o Modrinth não serve para o Bedrock")
        return instalar_mod(s, partes[1], loader, versao, set())
    if u.hostname in ("curseforge.com", "www.curseforge.com") and len(partes) >= 3 and partes[0] == "minecraft" and partes[1] in ("mc-mods", "bukkit-plugins", "plugins"):
        if s.bedrock:
            raise ValueError("links de mods/plugins do CurseForge não servem para o Bedrock")
        file_id = partes[4] if len(partes) >= 5 and partes[3] == "files" and partes[4].isdigit() else None
        mod_id = resolver_slug_cf(partes[2], partes[1], loader)
        return instalar_cf(s, mod_id, loader, versao, set(), file_id=file_id)
    nome = Path(unquote(u.path)).name
    fim = Path(nome).suffix.lower()
    if fim == ".zip" and not s.bedrock:  # textura: o servidor oferece o link aos jogadores
        arq = s.pasta / "server.properties"
        linhas = arq.read_text("utf-8").splitlines() if arq.exists() else []
        linhas = [x for x in linhas if not x.startswith(("resource-pack=", "resource-pack-sha1="))]
        arq.write_text("\n".join(linhas + ["resource-pack=" + url.replace("\\", "")]) + "\n", "utf-8")
        return s.escrever("Textura configurada. Ela será oferecida a quem entrar.")
    if fim not in ((".mcpack", ".mcaddon") if s.bedrock else (".jar",)):
        raise ValueError("use o link direto do arquivo (" + (".mcpack ou .mcaddon" if s.bedrock else ".jar ou .zip de textura") + ")")
    conferir_nome(s, nome)
    destino = (s.pasta if s.bedrock else s.extras()) / nome
    destino.parent.mkdir(exist_ok=True)
    baixar(url, destino)
    if s.bedrock:
        s.addon(destino)
    s.escrever("Instalado: " + nome)
