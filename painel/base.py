import os
import sys
import hashlib, threading
from pathlib import Path


if getattr(sys, "frozen", False):  # programa instalado: dados na pasta do usuário
    BASE = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "PainelMinecraft"
    BASE.mkdir(parents=True, exist_ok=True)
else:
    BASE = Path(__file__).resolve().parent.parent


INST = BASE / "instancias"


PORTA = 8766


SERVIDORES = {}


TRAVA = threading.Lock()


SEGREDO = BASE / "painel_senha.json"


AJUSTES = BASE / "painel_ajustes.json"


SESSOES, FALHAS = {}, []


SESSAO_TTL = 7 * 86400


try:
    import psutil  # opcional: mostra RAM e processador
except ImportError:
    psutil = None


def resumo(senha, sal):
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 200_000).hex()


LIXEIRA = BASE / "lixeira"


LIMITES = {"senha": 4096, "link": 2048, "props": 1 << 20, "arquivo": 500 << 20,
           "importar_enviar": 500 << 20, "arq_enviar": 500 << 20, "arq_salvar": 1 << 20}


LOADERS = ("fabric", "neoforge", "forge", "quilt", "paper")
