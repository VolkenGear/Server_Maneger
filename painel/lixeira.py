import json, time
from .base import BASE, LIXEIRA


def origens(novas=None):
    arq = LIXEIRA / ".origens.json"
    if novas is not None:
        arq.write_text(json.dumps(novas), "utf-8")
        return novas
    try:
        return json.loads(arq.read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def lixeira(caminho):
    """Nada é apagado de vez: vai para a pasta 'lixeira'."""
    LIXEIRA.mkdir(exist_ok=True)
    base, n = f"{int(time.time() * 1000)}", 0
    destino = LIXEIRA / f"{base}_{caminho.name}"
    while destino.exists():
        n += 1
        destino = LIXEIRA / f"{base}{n}_{caminho.name}"
    try:
        caminho.rename(destino)
    except OSError as e:
        raise OSError(f"não foi possível mover {caminho.name}. Ele pode estar em uso (OneDrive ou antivírus). {e}")
    origens({**origens(), destino.name: caminho.relative_to(BASE).as_posix()})


def item_lixeira(nome):
    alvo = LIXEIRA / nome
    if (not nome or nome.startswith(".") or "/" in nome or "\\" in nome or ".." in nome
            or not alvo.exists() or not alvo.resolve().is_relative_to(LIXEIRA.resolve())):
        raise ValueError("Item inválido.")
    return alvo


def listar_lixeira():
    itens = []
    for x in LIXEIRA.glob("*") if LIXEIRA.is_dir() else []:
        if x.name.startswith("."):
            continue
        arquivos = x.rglob("*") if x.is_dir() else [x]
        quando = x.name.split("_")[0][:10]
        itens.append({"item": x.name, "nome": x.name.split("_", 1)[-1],
                      "tipo": "instância" if x.is_dir() and origens().get(x.name, "instancias/x").count("/") == 1 else "pasta" if x.is_dir() else "arquivo",
                      "data": time.strftime("%d/%m/%Y %H:%M", time.localtime(int(quando))) if quando.isdigit() else "?",
                      "bytes": sum(f.stat().st_size for f in arquivos if f.is_file())})
    return sorted(itens, key=lambda i: i["item"], reverse=True)
