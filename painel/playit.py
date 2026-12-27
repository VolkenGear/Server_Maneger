import collections, os, re, shutil, subprocess, threading, time
from pathlib import Path
from .base import BASE, psutil
from .util import ler_ajustes


class PlayitManager:
    def __init__(self):
        self.proc = None
        self.log = collections.deque(maxlen=120)
        self.claim_url = ""
        self.enderecos = []
        self.trava = threading.Lock()
        self._ext_cache = (0, None)

    def exe(self):
        cfg = (ler_ajustes().get("playit_exe") or "").strip()
        if cfg:
            p = Path(cfg)
            return str(p) if p.is_file() else ""
        candidatos = [
            BASE / "playit" / "playit.exe",
            BASE / "playit.exe",
            BASE / "playit" / "playit",
            BASE / "playit",
        ]
        if os.name == "nt":
            pf = os.environ.get("ProgramFiles", r"C:\Program Files")
            pfx = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
            la = os.environ.get("LOCALAPPDATA", "")
            candidatos += [
                Path(pf) / "playit_gg" / "bin" / "playit.exe",
                Path(pfx) / "playit_gg" / "bin" / "playit.exe",
                Path(la) / "playit_gg" / "playit.exe" if la else Path(),
                Path(la) / "Programs" / "playit_gg" / "playit.exe" if la else Path(),
            ]
        for c in candidatos:
            if c.parts and c.is_file():
                return str(c)
        return shutil.which("playit") or shutil.which("playit.exe") or ""

    def rodando(self):
        return self.proc is not None and self.proc.poll() is None

    def externo(self):
        if not psutil or self.rodando():
            return False
        agora = time.time()
        if agora - self._ext_cache[0] < 4:
            return bool(self._ext_cache[1])
        achado = None
        for p in psutil.process_iter(["name"]):
            nome = (p.info.get("name") or "").lower()
            if nome in ("playit.exe", "playit", "playitd.exe"):
                achado = p
                break
        self._ext_cache = (agora, achado)
        return bool(achado)

    def _ler(self, saida, proc):
        for raw in saida:
            linha = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", raw).strip()
            if not linha:
                continue
            with self.trava:
                self.log.append(linha)
                mc = re.search(r"https://playit\.gg/claim/[\w-]+", linha)
                if mc:
                    self.claim_url = mc[0]
                for ma in re.findall(r"(?:[a-z0-9-]+\.)+(?:joinmc\.link|gl\.at\.ply\.gg|ply\.gg)(?::\d{2,5})?", linha, re.I):
                    if ma not in self.enderecos:
                        self.enderecos.append(ma)
        proc.wait()

    def iniciar(self):
        if self.rodando():
            return
        if self.externo():
            raise ValueError("O playit.gg já está aberto fora do painel.")
        exe = self.exe()
        if not exe:
            raise ValueError("playit.exe não encontrado. Baixe em playit.gg/download ou informe o caminho em Ajustes do painel.")
        with self.trava:
            self.log.clear()
            self.claim_url = ""
            self.enderecos = []
        try:
            self.proc = subprocess.Popen(
                [exe], cwd=str(Path(exe).parent),
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as e:
            raise ValueError(f"Não foi possível iniciar o playit: {e}")
        threading.Thread(target=self._ler, args=(self.proc.stdout, self.proc), daemon=True).start()

    def parar(self):
        if not self.rodando():
            return
        proc = self.proc
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)
        self.proc = None

    def status(self):
        aj = ler_ajustes()
        exe = self.exe()
        with self.trava:
            return {
                "encontrado": bool(exe),
                "exe": exe,
                "rodando": self.rodando(),
                "externo": self.externo(),
                "claim_url": self.claim_url,
                "enderecos": list(self.enderecos),
                "log": list(self.log)[-40:],
                "salvo": (aj.get("playit_addr") or "").strip(),
                "salvo_java": (aj.get("playit_java") or aj.get("playit_addr") or "").strip(),
                "salvo_bedrock": (aj.get("playit_bedrock") or "").strip(),
                "exe_cfg": (aj.get("playit_exe") or "").strip(),
            }


PLAYIT = PlayitManager()
