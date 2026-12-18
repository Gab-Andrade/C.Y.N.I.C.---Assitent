/* =====================================================================
   C.Y.N.I.C. — Caronas (BlaBlaCar)
   Avisos fixos na tela + painel [C] com os trechos da semana.
   O script.js chama window.cynicCaronas.tratar(d) para as mensagens de carona.
   ===================================================================== */
(() => {
'use strict';

const pilha = document.createElement('div');
pilha.className = 'avisos-caronas';
pilha.setAttribute('aria-live', 'polite');
document.body.appendChild(pilha);

const painel = document.createElement('section');
painel.className = 'painel-caronas';
painel.hidden = true;
painel.setAttribute('aria-label', 'Caronas da semana');
document.body.appendChild(painel);

let estado = null;

async function api(rota, metodo = 'GET', corpo) {
    const r = await fetch(rota, {
        method: metodo,
        headers: corpo ? { 'Content-Type': 'application/json' } : undefined,
        body: corpo ? JSON.stringify(corpo) : undefined
    });
    return r.json();
}

function el(tag, classe, texto) {
    const e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto != null) e.textContent = texto;
    return e;
}

function botao(texto, acao, classe) {
    const b = el('button', classe || '', texto);
    b.type = 'button';
    b.addEventListener('click', acao);
    return b;
}

function cartao(tipo, titulo, texto) {
    const c = el('article', 'aviso-carona ' + tipo);
    c.append(el('h3', '', titulo), el('p', '', texto));
    const acoes = el('div', 'acoes');
    c.append(acoes);
    const fechar = botao('×', () => c.remove(), 'fechar');
    fechar.setAttribute('aria-label', 'Fechar aviso');
    c.append(fechar);
    pilha.prepend(c);
    return acoes;
}

function abrirBuscas() {
    api('/api/caronas/abrir', 'POST').then((r) => mostrarResposta(r.mensagem)).catch(() => {});
}

function mostrarResposta(texto) {
    if (!texto) return;
    const acoes = cartao('info', 'CARONAS', texto);
    setTimeout(() => acoes.parentElement && acoes.parentElement.remove(), 8000);
}

function escolherSemana(opcoes, padrao) {
    pilha.querySelectorAll('.aviso-carona.pergunta').forEach((x) => x.remove());
    const acoes = cartao('pergunta', 'CARONAS DA SEMANA', 'Quais caronas você quer esta semana?');
    const lista = el('div', 'opcoes');
    for (const o of opcoes) {
        const lab = el('label');
        const cb = document.createElement('input');
        cb.type = 'checkbox';
        cb.value = o.id;
        cb.checked = (padrao || []).includes(o.id);
        lab.append(cb, document.createTextNode(' ' + o.nome));
        lista.append(lab);
    }
    acoes.before(lista);
    acoes.append(botao('Salvar', async () => {
        const ids = [...lista.querySelectorAll('input:checked')].map((x) => x.value);
        const r = await api('/api/caronas', 'POST', { trechos: ids });
        acoes.parentElement.remove();
        mostrarResposta(r.mensagem);
        atualizar(r);
    }));
}

function avisoCarona(d) {
    const c = d.carona;
    const acoes = cartao('achou', 'CARONA: ' + (c.trecho_nome || '').toUpperCase(), d.mensagem);
    acoes.append(
        botao('Abrir no BlaBlaCar', () => window.open(c.url, '_blank', 'noopener')),
        botao('Achei minha carona', async () => {
            const r = await api('/api/caronas/' + encodeURIComponent(c.trecho) + '/encontrada', 'POST');
            pilha.querySelectorAll('.aviso-carona.achou').forEach((x) => {
                if (x.dataset.trecho === c.trecho) x.remove();
            });
            atualizar(r);
            mostrarResposta('Beleza, parei de procurar ' + (c.trecho_nome || 'esse trecho').toLowerCase() + '.');
        })
    );
    acoes.parentElement.dataset.trecho = c.trecho;
}

function atualizar(dados) {
    if (dados && dados.trechos) estado = dados;
    desenharPainel();
}

function desenharPainel() {
    painel.replaceChildren();
    painel.append(el('h2', '', 'CARONAS DA SEMANA'));
    if (!estado || !estado.definida) {
        painel.append(el('p', 'vazio', 'Semana ainda não definida.'));
        painel.append(botao('Escolher trechos', () => escolherSemana(
            [{ id: 'sex-ida', nome: 'Sexta ida' }, { id: 'sab-ida', nome: 'Sábado ida' }, { id: 'dom-volta', nome: 'Domingo volta' }],
            ['sex-ida', 'dom-volta'])));
        return;
    }
    const ul = el('ul');
    if (!estado.trechos.length) ul.append(el('li', 'vazio', 'Nenhuma carona esta semana.'));
    for (const t of estado.trechos) {
        const li = el('li', t.status);
        const data = t.data.split('-').reverse().slice(0, 2).join('/');
        li.append(el('span', 'nome', `${t.nome} ${data} ${t.inicio}–${t.fim}`));
        li.append(el('span', 'rota', `${t.origem} → ${t.destino}`));
        li.append(botao(t.status === 'encontrada' ? 'ACHADA ✓ (desfazer)' : 'PROCURANDO', async () => {
            const nova = t.status !== 'encontrada';
            atualizar(await api(`/api/caronas/${encodeURIComponent(t.id)}/encontrada?encontrada=${nova}`, 'POST'));
        }, 'status'));
        ul.append(li);
    }
    painel.append(ul);
    const rodape = el('p', 'rodape',
        `Última olhada: ${estado.ultima_verificacao ? estado.ultima_verificacao.replace('T', ' ') : 'nunca'} · ` +
        `Próximo lembrete: ${estado.proximo_lembrete}`);
    painel.append(rodape);
    const acoes = el('div', 'acoes');
    acoes.append(botao('Abrir buscas agora', abrirBuscas), botao('Mudar trechos', () => escolherSemana(
        [{ id: 'sex-ida', nome: 'Sexta ida' }, { id: 'sab-ida', nome: 'Sábado ida' }, { id: 'dom-volta', nome: 'Domingo volta' }],
        estado.trechos.map((t) => t.id))));
    painel.append(acoes);
}

function alternarPainel() {
    painel.hidden = !painel.hidden;
    if (!painel.hidden) api('/api/caronas').then(atualizar).catch(() => desenharPainel());
}

function tratar(d) {
    if (d.estado === 'aviso_carona') avisoCarona(d);
    else if (d.estado === 'caronas_lembrete') {
        const acoes = cartao('lembrete', 'CARONAS', d.mensagem);
        acoes.append(botao('Abrir buscas', () => { abrirBuscas(); acoes.parentElement.remove(); }));
    } else if (d.estado === 'caronas_pergunta') escolherSemana(d.opcoes, d.padrao);
    else if (d.estado === 'caronas_estado') atualizar(d.caronas);
    else if (d.estado === 'caronas_erro') cartao('erro', 'CARONAS', d.mensagem);
}

window.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName)) return;
    if (e.key.toLowerCase() === 'c') alternarPainel();
});
const btnC = document.getElementById('b-c');
if (btnC) btnC.addEventListener('click', alternarPainel);

window.cynicCaronas = { tratar };
})();
