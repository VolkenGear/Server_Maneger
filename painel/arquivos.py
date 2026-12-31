"""Gerenciador de arquivos, limitado à pasta da instância."""
from pathlib import Path
from .lixeira import lixeira

PROTEGIDOS = {"painel.json", "tipo.json"}  # mexem no que o painel executa
MAX_EDITAR = 1 << 20


def caminho(s, rel, raiz_ok=False):
    raiz = s.pasta.resolve()
    rel = (rel or "").replace("\\", "/").strip("/")
    partes = rel.split("/") if rel else []
    # no Windows, ":" abre fluxos ocultos e ponto/espaço no fim são ignorados
    if any(p in ("", ".", "..") or ":" in p or p != p.rstrip(". ") for p in partes):
        raise ValueError("Caminho inválido.")
    alvo = raiz.joinpath(*partes).resolve()
    if not alvo.is_relative_to(raiz) or (alvo == raiz and not raiz_ok):
        raise ValueError("Caminho fora da pasta da instância.")
    return alvo


def gravavel(s, rel):
    alvo = caminho(s, rel)
    if alvo.name.lower() in PROTEGIDOS or "~" in alvo.name:
        raise ValueError("Esse arquivo é protegido pelo painel.")
    return alvo


def listar(s, rel):
    pasta = caminho(s, rel, raiz_ok=True)
    if not pasta.is_dir():
        raise ValueError("Pasta não encontrada.")
    itens = []
    for x in pasta.iterdir():
        try:
            st = x.stat()
        except OSError:
            continue
        itens.append({"nome": x.name, "pasta": x.is_dir(), "bytes": st.st_size, "quando": int(st.st_mtime)})
    return sorted(itens, key=lambda i: (not i["pasta"], i["nome"].lower()))


def ler(s, rel):
    arq = caminho(s, rel)
    if not arq.is_file() or arq.stat().st_size > MAX_EDITAR:
        raise ValueError("Só dá para editar arquivos de texto de até 1 MB.")
    dados = arq.read_bytes()
    try:
        if b"\0" in dados:
            raise UnicodeError
        return dados.decode("utf-8")
    except UnicodeError:
        raise ValueError("Esse arquivo não é um texto UTF-8.")


def salvar(s, rel, dados):
    arq = gravavel(s, rel)
    if not arq.is_file():
        raise ValueError("Arquivo não encontrado.")
    copia = arq.with_name(arq.name + ".bak")
    copia.write_bytes(arq.read_bytes())
    arq.write_bytes(dados)


def nova_pasta(s, rel):
    alvo = gravavel(s, rel)
    if alvo.exists():
        raise ValueError("Já existe algo com esse nome.")
    alvo.mkdir()


def renomear(s, rel, novo):
    alvo = gravavel(s, rel)
    if not novo or "/" in novo or "\\" in novo:
        raise ValueError("Nome inválido.")
    destino = gravavel(s, alvo.parent.relative_to(s.pasta.resolve()).joinpath(novo).as_posix())
    if destino.exists():
        raise ValueError("Já existe algo com esse nome.")
    alvo.rename(destino)


def apagar(s, rel):
    lixeira(gravavel(s, rel))
