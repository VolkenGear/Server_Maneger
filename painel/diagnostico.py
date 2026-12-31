"""Lê os logs de um servidor Java e explica por que ele não abriu."""
import re
from .servidores import DICAS

IGNORAR = {"minecraft", "java", "forge", "neoforge", "fabricloader", "fabric-loader", "quilt_loader"}


def _fim(arq):
    try:
        with open(arq, "rb") as f:
            f.seek(max(0, arq.stat().st_size - 400_000))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def analisar_texto(texto):
    achados, faltam = [], set()
    for padrao in (r"requires (?:any |version \S+(?: or later)? of |.{0,60}? of )(?:mod )?'?[^'\n(]*?'?\s*\(?([a-z][a-z0-9_-]+)\)?, which is missing",
                   r"Mod ID: '([a-z0-9_-]+)', Requested by: '[^']+', Expected range: '[^']*', Actual version: '\[MISSING\]'"):
        faltam.update(re.findall(padrao, texto))
    for mod in sorted(faltam - IGNORAR):
        achados.append({"texto": f"Falta a dependência “{mod}”.", "instalar": "fabric-api" if mod == "fabric" else mod})
    if re.search(r"requires .{0,80}(?:of 'Minecraft'|\(minecraft\)).{0,80}(?:wrong version|is present)", texto):
        achados.append({"texto": "Há um mod feito para outra versão do Minecraft."})
    if re.search(r"invalid dist DEDICATED_SERVER|Attempted to load class net[./]minecraft[./]client|"
                 r"ClassNotFoundException: net\.minecraft\.client|in environment type SERVER", texto):
        achados.append({"texto": "Um mod só de cliente está no servidor.", "cliente": True})
    for padrao, dica in DICAS:
        if re.search(padrao, texto):
            achados.append({"texto": dica[0].upper() + dica[1:]})
    return achados


def diagnosticar(s):
    if s.bedrock:
        raise ValueError("O diagnóstico vale só para servidores Java.")
    texto = _fim(s.pasta / "logs" / "latest.log") + "\n" + _fim(s.pasta / "painel_console.log")
    return {"achados": analisar_texto(texto), "tem_log": bool(texto.strip())}
