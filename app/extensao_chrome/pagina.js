// Roda na busca do BlaBlaCar que você abriu. Lê os resultados, confere o trajeto das caronas
// que passaram no primeiro filtro e manda tudo para o C.Y.N.I.C. Nunca clica em reservar.
(() => {
  const MAX_CARONAS = 10;
  let seq = 0;

  function servidor(rota, corpo) {
    return new Promise((resolve) => {
      const idPedido = ++seq;
      const ouvir = (ev) => {
        if (ev.source !== window || !ev.data || ev.data.cynic !== 'resposta' || ev.data.idPedido !== idPedido) return;
        window.removeEventListener('message', ouvir);
        resolve(ev.data.resposta);
      };
      window.addEventListener('message', ouvir);
      window.postMessage({ cynic: 'pedido', idPedido, rota, corpo }, '*');
    });
  }

  function selo(texto, cor) {
    let el = document.getElementById('cynic-selo');
    if (!el) {
      el = document.createElement('div');
      el.id = 'cynic-selo';
      el.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:2147483647;padding:10px 14px;' +
        'border-radius:8px;font:600 14px system-ui,sans-serif;color:#fff;box-shadow:0 4px 16px rgba(0,0,0,.3);max-width:340px';
      document.body.appendChild(el);
    }
    el.style.background = cor || '#0b3d4f';
    el.textContent = 'C.Y.N.I.C.: ' + texto;
  }

  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

  async function dadosDaBusca() {
    for (let i = 0; i < 40; i++) {
      const c = window.__INFRASTRUCTURE__cache || {};
      const k = Object.keys(c).find((x) => x.includes('/trip/search/'));
      if (k && c[k]) return c[k];
      await esperar(500);
    }
    return null;
  }

  // Extrai o array "legs" do HTML da página da carona (o objeto tem `undefined`, que não é JSON).
  function extrairLegs(html) {
    const marca = '"itinerary":{"legs":';
    const ini = html.indexOf(marca);
    if (ini < 0) return null;
    let i = ini + marca.length, nivel = 0, emTexto = false, escape = false;
    const comeco = i;
    for (; i < html.length; i++) {
      const ch = html[i];
      if (emTexto) {
        if (escape) escape = false;
        else if (ch === '\\') escape = true;
        else if (ch === '"') emTexto = false;
        continue;
      }
      if (ch === '"') emTexto = true;
      else if (ch === '[' || ch === '{') nivel++;
      else if (ch === ']' || ch === '}') { nivel--; if (nivel === 0) break; }
    }
    const trecho = html.slice(comeco, i + 1).replace(/:undefined/g, ':null');
    try { return JSON.parse(trecho); } catch (_) { return null; }
  }

  async function principal() {
    const params = new URLSearchParams(location.search);
    const origem = params.get('fn'), destino = params.get('tn'), data = params.get('db');
    if (!origem || !destino || !data) return;

    const busca = await dadosDaBusca();
    if (!busca) { selo('não encontrei os resultados nesta página.', '#8a4b00'); return; }

    selo('lendo as caronas...');
    const r = await servidor('/api/caronas/busca', { origem, destino, data, busca });
    if (!r.ok) { selo('não consegui falar com o C.Y.N.I.C. Ele está rodando?', '#8a1c1c'); return; }
    const { trecho, candidatas, mensagem } = r.dados;
    if (!trecho) { selo(mensagem || 'busca fora dos seus trechos.', '#555'); return; }
    if (!candidatas.length) { selo('nenhuma carona nova no seu horário por aqui.', '#555'); return; }

    let boas = 0;
    const lista = candidatas.slice(0, MAX_CARONAS);
    for (let n = 0; n < lista.length; n++) {
      selo(`conferindo trajetos (${n + 1}/${lista.length})...`);
      const id = lista[n];
      try {
        const html = await (await fetch('/trip?source=CARPOOLING&id=' + encodeURIComponent(id) + '&requested_seats=1',
          { credentials: 'include' })).text();
        const legs = extrairLegs(html);
        if (legs) {
          const t = await servidor('/api/caronas/trajeto', { trecho, id, legs });
          if (t.ok && t.dados.ok) boas++;
        }
      } catch (_) { /* segue para a próxima */ }
      await esperar(1500 + Math.random() * 1500);
    }
    selo(boas ? `${boas} carona(s) no seu padrão. Avisei na tela do C.Y.N.I.C.` : 'nenhuma carona nova sai direto da sua cidade.',
      boas ? '#0f6b3a' : '#555');
  }

  principal();
})();
