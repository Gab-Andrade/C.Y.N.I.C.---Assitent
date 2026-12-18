# Specs para o Claude Code

Cada arquivo é uma tarefa autocontida. Rode uma de cada vez, nesta ordem, sempre na raiz do projeto:

1. [01-monitor-blablacar.md](01-monitor-blablacar.md): monitor de caronas 3x ao dia, com aviso na tela e por voz.
2. [02-migracao-google-genai.md](02-migracao-google-genai.md): troca o pacote do Gemini, que foi descontinuado.
3. [03-caminho-apk.md](03-caminho-apk.md): prepara o app para virar APK (microfone no navegador, PWA, Capacitor).

Como usar: abra o Claude Code na pasta do projeto e diga, por exemplo,
"Leia docs/specs/01-monitor-blablacar.md e implemente".

## Regras que valem para todas as specs

- Trabalhe na branch `claude/project-thread-zti7b6` (já tem os commits do ambiente e do liga/desliga do e-mail). Commit ao final de cada spec.
- Python 3.14, ambiente em `.venv`. Rode sempre com `.\.venv\Scripts\python.exe`. Dependência nova: adicione em `requirements.txt` e a versão exata em `requirements-versoes.txt`.
- Rodar o servidor: `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000`.
- **Ao terminar um teste, encerre o servidor.** Ele abre o microfone e fica conversando em segundo plano.
- O app não lê `.env`: as chaves (GROQ_API_KEY, SPOTIFY_*, GEMINI_API_KEY) estão nas variáveis de ambiente do usuário Windows.
- Caminhos sempre via `app/config.py`. Preferências persistentes via `app/preferencias.py`. Dados locais em `app/storage/` (e ignorados no `.gitignore` se forem pessoais).
- Textos e comentários em português, como o resto do código.
