# Spec 03: preparar o C.Y.N.I.C. para virar APK

## Objetivo

O Gabriel quer, no futuro, um APK do C.Y.N.I.C. que ele vá melhorando em novas versões. Por enquanto o uso continua sendo no PC. Esta spec faz as mudanças de arquitetura que deixam o APK fácil depois, **sem quebrar o uso atual no PC**.

## Arquitetura atual e o problema

- `app/main.py` (FastAPI) serve a interface (`app/static/`) e um WebSocket `/ws`.
- O **microfone é o do PC que roda o servidor**: `motor_de_audicao` abre `sounddevice.InputStream`, detecta fala por volume, transcreve com faster-whisper e responde.
- A **voz sai pelo alto-falante do PC**: `worker_tts` gera o áudio com edge-tts e toca com `pygame`.
- O navegador hoje só mostra estados e textos.

Num celular, o servidor não vai estar no aparelho (Whisper, ChromaDB e Python não rodam bem num APK). Então o celular precisa **mandar o áudio do microfone dele** para o servidor e **tocar a resposta** que vem do servidor.

## Caminho escolhido

1. **Cérebro continua no servidor** (PC em casa agora; um servidor na nuvem depois, se ele quiser usar fora de casa).
2. **A interface web vira o app:** primeiro como PWA (instalável pelo Chrome do Android) e depois empacotada em APK com **Capacitor**, que gera um projeto Android a partir da pasta web. Novas versões do APK = novo build com `versionCode` maior.

## O que fazer nesta spec

### 1. Modo de áudio "cliente" (o principal)

Criar um segundo modo, escolhido pela variável de ambiente `CYNIC_AUDIO` = `servidor` (padrão, igual hoje) ou `cliente`:

- **Navegador captura o microfone:** usar `getUserMedia` + `AudioWorklet` para mandar PCM 16 kHz mono int16 pelo WebSocket como mensagens binárias, com um botão "segurar para falar" e também detecção de silêncio no cliente.
- **Servidor recebe os pedaços**, junta até o fim da fala, transcreve com o mesmo `model_whisper` e chama `consultar_ia`. Reaproveite a lógica de `motor_de_audicao` separando a parte "fonte de áudio" da parte "transcrever e responder".
- **Resposta em áudio volta para o navegador:** o servidor manda o MP3 do edge-tts (com o efeito de voz atual de `_aplicar_efeito`, exportado para MP3 ou WAV) como mensagem binária ou base64, e o navegador toca. No modo cliente, o `pygame` não toca nada no PC.
- A interface já tem o botão `[M] Microfone` (hoje só para a animação). No modo cliente ele passa a ligar o envio de áudio.

### 2. Endereço do servidor configurável

`app/static/script.js` monta a URL do WebSocket a partir de `location.host`. No APK a página vai estar embutida, então permita configurar o endereço do servidor (ex.: `http://192.168.x.x:8000`), salvo no `localStorage`, com o `location.host` como padrão.

### 3. PWA

- `app/static/manifest.webmanifest` (nome "C.Y.N.I.C.", ícones 192 e 512, `display: standalone`, cores do HUD) e um service worker simples que só guarda a interface em cache.
- O `getUserMedia` exige HTTPS ou localhost. Documente como acessar do celular na rede de casa: opção A, HTTPS local com `mkcert`, rodando o uvicorn com `--ssl-keyfile`/`--ssl-certfile`; opção B, um túnel HTTPS (ex.: Cloudflare Tunnel ou Tailscale Funnel).

### 4. Segurança mínima antes de expor na rede

Hoje qualquer um na rede poderia usar o `/ws` e as rotas `/api/*`, e o C.Y.N.I.C. abre programas e lê e-mail. Antes de aceitar conexões fora de `127.0.0.1`, exija um token simples (variável de ambiente `CYNIC_TOKEN`, enviado pelo app no primeiro contato do WebSocket e no cabeçalho das rotas `/api/*`). No modo cliente, `abrir_programa` continua abrindo no PC (deixe isso claro no guia).

### 5. Só documentar (não implementar agora)

Em `docs/apk.md`: passo a passo para gerar o APK com Capacitor (`npm init`, `@capacitor/core`, `@capacitor/android`, `npx cap add android`, permissões de microfone e internet no `AndroidManifest.xml`, build no Android Studio, como subir o `versionCode`/`versionName` a cada versão) e o que muda se o servidor for para a nuvem (Whisper na CPU de um servidor pequeno é lento; considerar a API de transcrição do Groq).

## Critério de pronto

- [ ] Com `CYNIC_AUDIO` não definido, tudo funciona exatamente como antes no PC.
- [ ] Com `CYNIC_AUDIO=cliente`, abrindo `http://localhost:8000` no Chrome do PC, dá para falar pelo microfone do navegador e ouvir a resposta tocada pelo navegador, sem som saindo pelo `pygame`.
- [ ] A interface é instalável como PWA no Chrome (manifest e service worker válidos no Lighthouse/DevTools).
- [ ] Endereço do servidor configurável na interface.
- [ ] Token exigido quando o servidor escuta fora de `127.0.0.1`.
- [ ] `docs/apk.md` escrito.
- [ ] Servidor encerrado ao final dos testes. Commit feito.
