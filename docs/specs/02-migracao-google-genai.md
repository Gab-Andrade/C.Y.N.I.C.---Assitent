# Spec 02: migrar o Gemini de `google.generativeai` para `google.genai`

## Contexto

O C.Y.N.I.C. escolhe o "cérebro" pela variável `IA_ATIVA` em `app/cerebro.py` (hoje `"GROQ"`). O caminho do Gemini usa o pacote `google-generativeai`, que o Google descontinuou: ele não recebe mais correções e mostra um `FutureWarning` toda vez que o servidor sobe. O substituto oficial é o pacote `google-genai` (import `from google import genai`). O `google-genai` já aparece em `requirements-versoes.txt` (2.28.0).

Onde o Gemini é usado hoje em `app/cerebro.py`:
- `genai.configure(api_key=...)` no carregamento do módulo;
- `_modelo_gemini()` cria um `GenerativeModel` com `system_instruction=instrucao_sistema()`. A instrução muda quando o e-mail é ligado/desligado, por isso o modelo é criado a cada chamada;
- `_partes_gemini()` faz streaming com `generate_content(..., stream=True)` e devolve pedaços de texto.

## O que fazer

1. Trocar `google-generativeai` por `google-genai` no `requirements.txt` e no `requirements-versoes.txt`, e desinstalar o antigo do `.venv`.
2. Em `app/cerebro.py`, criar um cliente `genai.Client(api_key=CHAVE_API_GEMINI)` só se a chave existir, e reescrever `_partes_gemini()` com `client.models.generate_content_stream(model=MODELO_GEMINI, contents=..., config=types.GenerateContentConfig(system_instruction=instrucao_sistema(), max_output_tokens=400, temperature=0.7))`, entregando `chunk.text` quando não for vazio.
3. Consultar a documentação atual do `google-genai` antes de escrever, porque a API muda entre versões. Confirmar também que `MODELO_GEMINI = "gemini-3.5-flash"` ainda é um nome válido, e trocar pelo modelo Flash atual se não for.
4. Manter o Groq como padrão (`IA_ATIVA = "GROQ"`) e não mudar nada no caminho do Groq.
5. Opcional, se for simples: permitir escolher o cérebro pela variável de ambiente `CYNIC_IA` (`GROQ` ou `GEMINI`), com `GROQ` como padrão, para não precisar editar o código.

## Critério de pronto

- [ ] O servidor sobe sem o `FutureWarning` do `google.generativeai`.
- [ ] Com `IA_ATIVA = "GEMINI"` e `GEMINI_API_KEY` definida, `consultar_ia_stream("teste")` devolve frases, e a instrução muda quando o e-mail é ligado/desligado.
- [ ] Sem `GEMINI_API_KEY`, o caminho do Gemini devolve a mensagem de falha de sempre, sem quebrar o import.
- [ ] Groq continua funcionando igual.
- [ ] `docs/guia-completo.md` atualizado onde fala do Gemini.
- [ ] Servidor encerrado ao final dos testes. Commit feito.
