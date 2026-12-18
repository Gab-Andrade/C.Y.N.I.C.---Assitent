// Ponte entre a página (pagina.js, que vê os dados do BlaBlaCar) e o background (que fala com o servidor).
window.addEventListener('message', (ev) => {
  if (ev.source !== window || !ev.data || ev.data.cynic !== 'pedido') return;
  const { idPedido, rota, corpo } = ev.data;
  if (rota !== '/api/caronas/busca' && rota !== '/api/caronas/trajeto') return;
  chrome.runtime.sendMessage({ rota, corpo }, (resposta) => {
    window.postMessage({ cynic: 'resposta', idPedido, resposta: resposta || { ok: false, erro: 'sem resposta' } }, '*');
  });
});
