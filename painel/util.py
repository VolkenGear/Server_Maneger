import hashlib, json, platform, re, shutil, subprocess, threading, urllib.error, urllib.request, zipfile
from pathlib import Path
from .base import AJUSTES, BASE, LOADERS


def ram_de(s, pedido=None):
    valor = str(s.opcoes().get("ram") or pedido or 2)
    if not valor.isdigit() or not 1 <= int(valor) <= 64:
        raise ValueError("A RAM deve ser um número inteiro de 1 a 64.")
    return int(valor)


def validar(loader, versao):
    if loader not in LOADERS or not re.fullmatch(r"\d+(\.\d+){1,2}", versao or ""):
        raise ValueError("Informe o carregador e a versão do Minecraft na aba Mods.")


def conferir_nome(s, nome):
    m = re.search(r"mc(\d+\.\d+(?:\.\d+)?)|(?<![\d.])(1\.(?:1[2-9]|2\d)(?:\.\d+)?)(?![\d.])", nome)
    versao, achada = detectar(s).get("versao"), m and (m[1] or m[2])
    if versao and achada and versao != achada and not versao.startswith(achada + "."):
        s.escrever(f"AVISO: {nome} parece ser do Minecraft {achada}, mas a instância é {versao}.")


def detectar(s):
    """Carregador e versão: tipo.json ou pistas seguras na pasta."""
    try:
        return json.loads((s.pasta / "tipo.json").read_text("utf-8"))
    except (OSError, ValueError):
        pass
    achado, log = {}, ""
    try:
        with open(s.pasta / "logs" / "latest.log", encoding="utf-8", errors="replace") as f:
            log = f.read(200_000)
    except OSError:
        pass
    m = re.search(r"Loading Minecraft (\S+) with (Fabric|Quilt)", log)
    v = m or re.search(r"Starting minecraft server version (\S+)", log)
    if v:
        achado["versao"] = v[1]
    else:
        pastas = [x.name for x in s.pasta.glob("versions/*") if x.is_dir()]
        if len(pastas) == 1:
            achado["versao"] = pastas[0]
    if m:
        achado["loader"] = m[2].lower()
    else:
        for loader, pista in (("paper", "paper.txt"), ("neoforge", "libraries/net/neoforged/neoforge"),
                              ("forge", "libraries/net/minecraftforge/forge"), ("quilt", "quilt-server-launch.jar"),
                              ("fabric", "libraries/net/fabricmc/fabric-loader")):
            if (s.pasta / pista).exists():
                achado["loader"] = loader
                break
    return achado


def extrair_zip_seguro(zf, destino, membros=None, max_arquivos=10000, max_bytes=2 * 1024**3):
    destino, total = Path(destino).resolve(), 0
    if membros is None:
        membros = [(i, i.filename) for i in zf.infolist()]
    if len(membros) > max_arquivos:
        raise ValueError("o zip tem arquivos demais")
    for info, nome in membros:
        alvo = (destino / nome).resolve()
        if not alvo.is_relative_to(destino):
            raise ValueError("o zip tem um caminho perigoso")
        if info.is_dir():
            alvo.mkdir(parents=True, exist_ok=True)
            continue
        alvo.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as origem, open(alvo, "wb") as saida:
            while parte := origem.read(1 << 20):
                total += len(parte)
                if total > max_bytes:
                    raise ValueError("o zip é grande demais descompactado")
                saida.write(parte)


RUNTIMES = BASE / "runtimes"  # Javas baixados pelo painel


TRAVA_JAVA = threading.Lock()


def java_necessario(versao):
    m = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", versao or "")
    if not m:
        return None
    a, b, c = int(m[1]), int(m[2]), int(m[3] or 0)
    if a >= 26:
        return 25
    if a != 1:
        return None
    return 21 if (b, c) >= (20, 5) else 17 if b >= 17 else 8


def runtime(numero):
    return next((str(x) for x in (RUNTIMES / str(numero)).glob("*/bin/java.exe")), None)


def baixar_java(numero, avisar):
    with TRAVA_JAVA:
        if runtime(numero):
            return
        arch = "aarch64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
        dados = baixar(f"https://api.adoptium.net/v3/assets/latest/{numero}/hotspot?"
                       f"architecture={arch}&image_type=jre&os=windows&vendor=eclipse")
        if not dados:
            raise ValueError(f"o Adoptium não tem Java {numero} para este PC")
        pacote = dados[0]["binary"]["package"]
        RUNTIMES.mkdir(exist_ok=True)
        arq, temp = RUNTIMES / f"{numero}.zip", RUNTIMES / f"{numero}.tmp"
        avisar(f"Baixando Java {numero} (Temurin)...")
        baixar(pacote["link"], arq)
        with open(arq, "rb") as f:
            soma = hashlib.sha256()
            while parte := f.read(1 << 20):
                soma.update(parte)
        if soma.hexdigest() != pacote["checksum"]:
            arq.unlink()
            raise ValueError("o download do Java veio corrompido. Tente de novo.")
        shutil.rmtree(temp, ignore_errors=True)
        with zipfile.ZipFile(arq) as z:
            extrair_zip_seguro(z, temp)
        shutil.rmtree(RUNTIMES / str(numero), ignore_errors=True)
        temp.rename(RUNTIMES / str(numero))
        arq.unlink()
        avisar(f"Java {numero} instalado.")


def javas():
    achados = [str(j) for f in ("Java", "Eclipse Adoptium", "Microsoft")
            for j in Path("C:/Program Files", f).glob("*/bin/java.exe")]
    achados += [str(j) for j in RUNTIMES.glob("*/*/bin/java.exe")]
    return achados or [x for x in [shutil.which("java")] if x]


def java_versao(java_cmd):
    caminho = str(Path(shutil.which(java_cmd) or java_cmd))
    m = re.search(r"(?:jdk|jre)-?(\d+)", caminho, re.I)
    if not m:
        m = re.search(r"runtimes[\\/](\d+)", caminho)
    if not m:
        try:
            saida = subprocess.run([java_cmd, "-version"], capture_output=True, text=True, timeout=5).stderr
            m = re.search(r'version "(\d+)', saida)
        except (OSError, subprocess.SubprocessError):
            return None
    return int(m[1]) if m else None


def jvm_flags(modo, ram, java_cmd):
    if modo == "zgc":
        v = java_versao(java_cmd) or 0
        if v >= 23:
            return [f"-Xmx{ram}G", "-XX:+UseZGC"]
        if v >= 21:
            return [f"-Xmx{ram}G", "-XX:+UseZGC", "-XX:+ZGenerational"]
    if modo == "aikar":
        xms = max(1, ram // 2)
        grande = ram >= 12
        return [
            f"-Xms{xms}G", f"-Xmx{ram}G",
            "-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=200",
            "-XX:+UnlockExperimentalVMOptions", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch",
            f"-XX:G1NewSizePercent={40 if grande else 30}", f"-XX:G1MaxNewSizePercent={50 if grande else 40}",
            f"-XX:G1HeapRegionSize={'16M' if grande else '8M'}", f"-XX:G1ReservePercent={15 if grande else 20}",
            "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4",
            f"-XX:InitiatingHeapOccupancyPercent={20 if grande else 15}",
            "-XX:G1MixedGCLiveThresholdPercent=90", "-XX:G1RSetUpdatingPauseTimePercent=5",
            "-XX:SurvivorRatio=32", "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1",
        ]
    return [f"-Xmx{ram}G"]


def aviso_java(s):
    if not s or s.bedrock or s.java_faltando():
        return ""
    versao = detectar(s).get("versao", "")
    if not re.fullmatch(r"1\.20(\.[1-4])?|1\.1[89](\.\d)?", versao):
        return ""
    v = java_versao(s.java())
    return f"Para o Minecraft {versao}, o Java 17 costuma ser mais compatível com mods." if v and v >= 21 else ""


def postar_json(url, payload, agente="server-maneger/1.0"):
    corpo = json.dumps(payload).encode("utf-8")
    pedido = urllib.request.Request(url, data=corpo, headers={"User-Agent": agente, "Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=30) as r:
        return json.load(r)


def baixar(url, destino=None, agente="server-maneger/1.0", headers=None):
    cabecalhos = {"User-Agent": agente, **(headers or {})}
    pedido = urllib.request.Request(url, headers=cabecalhos)
    with urllib.request.urlopen(pedido, timeout=60) as r:
        if destino is None:
            return json.load(r)
        parcial = destino.with_suffix(".parte")
        with open(parcial, "wb") as f:
            shutil.copyfileobj(r, f)
        parcial.replace(destino)


def ler_ajustes():
    try:
        return json.loads(AJUSTES.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def salvar_ajustes(novos):
    atual = {**ler_ajustes(), **novos}
    AJUSTES.write_text(json.dumps(atual, indent=2), "utf-8")
    return atual


def dir_bytes(pasta):
    if not pasta or not pasta.is_dir():
        return 0
    total = 0
    for f in pasta.rglob("*"):
        if f.is_file():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return total
