# Configuração do Painel Admin (Decap CMS)

## O que foi configurado

- Pasta `/admin` → interface do Decap CMS
- Arquivo `content/site.json` → todos os textos editáveis do site
- Pasta `/uploads` → imagens e GIFs que você subir pelo admin
- O site carrega automaticamente o conteúdo do JSON

---

## Como ativar (passo a passo)

### 1. Subir os arquivos no repositório

Coloque toda a pasta `painel-minecraft` no seu repositório GitHub  
(`VolkenGear/Server_Maneger` ou o repositório onde o site está).

A estrutura final deve ficar assim:

```
/
├── index.html
├── styles.css
├── script.js
├── content-loader.js
├── content/
│   └── site.json
├── uploads/          (pasta vazia por enquanto)
└── admin/
    ├── index.html
    └── config.yml
```

### 2. Criar um GitHub OAuth App (obrigatório)

1. Acesse: https://github.com/settings/developers
2. Clique em **New OAuth App**
3. Preencha:
   - **Application name**: `Painel Minecraft CMS`
   - **Homepage URL**: a URL do seu site (ex: `https://volkengear.github.io/Server_Maneger`)
   - **Authorization callback URL**: `https://api.netlify.com/auth/done`  
     *(mesmo se não usar Netlify, essa é a URL padrão do Decap)*
4. Clique em **Register application**
5. Anote o **Client ID**
6. Gere um **Client Secret** e guarde

### 3. Configurar o backend no config.yml

Abra o arquivo `admin/config.yml` e verifique:

```yaml
backend:
  name: github
  repo: VolkenGear/Server_Maneger   # ← confirme o nome do repositório
  branch: main                     # ← ou master
```

### 4. Acessar o admin

Depois de publicar o site, acesse:

```
https://SEU-SITE.com/admin/
```

Você vai fazer login com o GitHub.  
**Importante**: o GitHub já tem suporte a 2FA (Google Authenticator).  
Ative a autenticação de dois fatores na sua conta do GitHub para ter a segurança que você queria.

---

## O que você consegue editar

No painel `/admin` você pode:

- Alterar qualquer texto do site (títulos, subtítulos, avisos, etc.)
- Editar os cards de Recursos
- Mudar os passos de “Como começar”
- Editar a lista de Segurança
- Alterar os comandos da área de Desenvolvedores
- Enviar imagens e GIFs (ficam na pasta `uploads`)

As mudanças são salvas como commits no repositório.  
O site atualiza automaticamente (ou após o deploy, dependendo de como você hospeda).

---

## Alternativa mais simples (se o OAuth der trabalho)

Se quiser algo mais fácil de configurar:

1. Hospede o site no **Netlify** (grátis)
2. Ative **Netlify Identity** + **Git Gateway**
3. Troque no `config.yml` o backend para:

```yaml
backend:
  name: git-gateway
  branch: main
```

Assim o login fica pelo e-mail + senha (e o Netlify também permite 2FA).

---

## Segurança

- O acesso ao `/admin` é protegido pelo login do GitHub.
- Ative **2FA no GitHub** (Settings → Password and authentication → Two-factor authentication).
- Use o Google Authenticator ou Authy normalmente no GitHub.
- Só quem tem permissão de escrita no repositório consegue editar.

---

## Observação importante

Como o site é HTML estático, as mudanças de texto só aparecem depois que:

1. Você salva no Decap (cria um commit)
2. O GitHub Pages / Netlify faz o deploy de novo

Isso normalmente leva de 30 segundos a 2 minutos.
