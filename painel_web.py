"""Abra este arquivo para iniciar o painel."""
import sys, threading, webbrowser
from pathlib import Path
from painel.base import BASE, PORTA, SEGREDO
from painel.web import Rede, Web
from painel.servidores import guardiao

URL = f"http://127.0.0.1:{PORTA}"
TITULO = "server maneger"


def bandeja(janela):
    """Ícone perto do relógio: fechar a janela só esconde o painel."""
    try:
        import pystray
        from PIL import Image
        imagem = Image.open(Path(__file__).parent / "icone.ico")
    except (ImportError, OSError):
        return
    saindo = threading.Event()

    def sair(icone):
        saindo.set()
        janela.destroy()

    def ao_fechar():
        if saindo.is_set():
            return True
        threading.Thread(target=janela.hide).start()
        return False  # cancela o fechamento

    icone = pystray.Icon("painel", imagem, TITULO, pystray.Menu(
        pystray.MenuItem("Abrir painel", lambda: janela.show(), default=True),
        pystray.MenuItem("Sair (servidores continuam ligados)", sair)))
    janela.events.closing += ao_fechar
    icone.run_detached()
    return icone, saindo


def abrir(web):
    """Mostra o painel em janela própria; sem o pywebview, usa o navegador."""
    try:
        import webview
    except ImportError:
        webbrowser.open(URL)
        if web:
            web.serve_forever()
        return
    janela = webview.create_window(TITULO, URL, width=1280, height=800, min_size=(900, 600))
    extra = bandeja(janela) if web else None
    if web:
        def servir():
            web.serve_forever()  # termina com o botão "Fechar painel"
            if extra:
                extra[1].set()
            janela.destroy()
        threading.Thread(target=servir, daemon=True).start()
    webview.start(private_mode=False, storage_path=str(BASE / "janela"))
    if extra:
        extra[0].stop()


if __name__ == "__main__" and sys.argv[1:2] == ["--guardiao"]:
    guardiao(sys.argv[2], int(sys.argv[3]))
elif __name__ == "__main__":
    try:
        web = Rede(("0.0.0.0" if SEGREDO.exists() else "127.0.0.1", PORTA), Web)
    except OSError:
        web = None  # já está aberto: só mostra
    try:
        abrir(web)
    except KeyboardInterrupt:
        pass  # os servidores continuam abertos
