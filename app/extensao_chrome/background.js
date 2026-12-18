// Repassa as mensagens da página para o servidor local do C.Y.N.I.C.
const SERVIDOR = 'http://127.0.0.1:8000';

chrome.runtime.onMessage.addListener((msg, _sender, responder) => {
  fetch(SERVIDOR + msg.rota, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(msg.corpo)
  })
    .then((r) => r.json())
    .then((dados) => responder({ ok: true, dados }))
    .catch((erro) => responder({ ok: false, erro: String(erro) }));
  return true; // resposta assíncrona
});
