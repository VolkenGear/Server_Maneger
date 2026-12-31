# Painel Minecraft

Programa para Windows que cria e gerencia servidores Minecraft **Java** e **Bedrock** no seu próprio PC.

## Recursos
- Instâncias Vanilla, Paper, Fabric, NeoForge, Forge, Quilt e Bedrock
- Download automático do servidor e do Java certo para cada versão
- Mods e plugins pelo Modrinth e pelo CurseForge
- Console, jogadores, backups, lixeira e reinício diário
- Importação de mods e modpacks (.zip, .mrpack e listas) com prévia e desfazer
- Gerenciador de arquivos e diagnóstico de servidor que não abre
- Integração com o playit.gg para jogar com amigos pela internet
- Acesso pelo celular com senha
- Os servidores continuam ligados mesmo com o painel fechado

## Instalação
1. Abra a página de **Releases** e baixe `Instalar-PainelMinecraft.exe`.
2. Execute o instalador. Não é preciso instalar o Python.
3. Abra o **Painel Minecraft** pela área de trabalho.

O instalador não tem assinatura digital, então o Windows SmartScreen pode mostrar um aviso. Baixe somente por esta página.

## Primeiro servidor
1. Clique em **Nova instância**, escolha o tipo e a versão e aceite o EULA do Minecraft.
2. Aguarde o download e clique em **Iniciar**.
3. Para amigos de fora da sua rede, instale o [playit.gg](https://playit.gg/download) e configure em **Ajustes**.

Fechar a janela deixa o painel no ícone perto do relógio. O PC precisa ficar ligado enquanto o servidor roda.

## Segurança
- Nunca exponha a porta **8766** (o painel) na internet nem crie túnel para ela.
- O acesso pela rede local não é criptografado. Use uma senha forte e somente em redes de confiança.
- Mods e plugins executam código no seu PC. Instale apenas de fontes confiáveis.
- A busca no CurseForge exige sua própria chave de API.

Seus dados ficam em `%LOCALAPPDATA%\PainelMinecraft`.

## Para desenvolvedores
Com Python 3.9 ou superior:

    pip install psutil pywebview pystray pillow
    python painel_web.py

Para gerar o instalador, rode `criar_programa.bat` e compile `instalador.iss` no Inno Setup.

## Aviso
Projeto pessoal, desenvolvido com apoio de inteligência artificial. Não é um produto oficial do Minecraft e não tem vínculo com a Mojang ou a Microsoft.
