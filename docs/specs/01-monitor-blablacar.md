# Spec 01: monitor de caronas do BlaBlaCar

## Objetivo

O C.Y.N.I.C. procura caronas no BlaBlaCar 3 vezes ao dia para os trechos que o Gabriel quer na semana, e avisa (escrito na tela e por voz) quando aparece uma carona que obedece às regras de rota abaixo. Ele **só olha e avisa**. Nunca pede reserva, nunca faz login por conta própria e nunca paga.

## Contexto e decisões já tomadas

- O BlaBlaCar não tem API pública de busca de caronas. Os termos de uso (seção 11.1) proíbem robôs de coleta de dados, com risco de suspensão da conta. O Gabriel escolheu seguir assim mesmo, com **frequência baixa (3 vezes ao dia)** para parecer acesso humano. Não aumente a frequência.
- O site usa proteção antirrobô (DataDome). Se aparecer CAPTCHA ou bloqueio, **não tente resolver nem contornar**: pare a verificação, avise o Gabriel na tela ("o BlaBlaCar pediu verificação; abra o site e resolva") e tente de novo só no próximo horário.
- Reservar a carona fica com o Gabriel: o aviso traz um link que abre a carona no navegador padrão dele.

## Trechos da semana

Padrões do Gabriel (use como opções pré-marcadas):

| Dia | Janela de saída | Trecho |
|---|---|---|
| Sexta | 15:00 a 17:00 | Uberlândia → Ribeirão Preto |
| Sábado | 06:00 a 09:00 | Uberlândia → Ribeirão Preto |
| Domingo | depois das 16:00 | Ribeirão Preto → Uberlândia |

Casos excepcionais: Ribeirão Preto → São Joaquim da Barra, e São Joaquim da Barra → Uberlândia. Deixe dar para escolher qualquer combinação dessas 3 cidades.

**Perguntar a semana:** quando não houver trechos cadastrados para a semana atual (segunda a domingo), na primeira conversa da semana o C.Y.N.I.C. pergunta "Quais caronas você quer esta semana?". A resposta pode ser por voz (a IA devolve uma tag, ex.: `[CARONAS: sex-ida, dom-volta]`, que o código transforma em trechos) ou pelo painel da interface (abaixo). Por voz, aceite também "as de sempre" = sexta ida + domingo volta.

Guarde em `app/storage/caronas.json` (no `.gitignore`), algo como:

```json
{
  "semana": "2026-W51",
  "trechos": [
    {"id": "sex-ida", "origem": "Uberlândia", "destino": "Ribeirão Preto",
     "data": "2026-12-18", "inicio": "15:00", "fim": "17:00",
     "status": "procurando", "avisadas": []}
  ]
}
```

`status`: `procurando` ou `encontrada`. `avisadas`: ids de caronas já avisadas, para não repetir aviso.

## Busca (o que já foi verificado no site em 17/12/2026)

**URL de busca** (funciona sem coordenadas):
`https://www.blablacar.com.br/search?fn=Uberl%C3%A2ndia&tn=Ribeir%C3%A3o%20Preto&db=2026-12-19&seats=1`

O resultado vem embutido no HTML, em `window["__INFRASTRUCTURE__cache"]`, numa chave que contém `/trip/search/v9`. Cada viagem tem:
- `multimodalId.source`: use só `"CARPOOLING"` (ignore `PRO_PARTNER`, que é ônibus);
- `multimodalId.id`: id da carona;
- `travelDetails.itinerary.departure` e `.arrival`: `primaryLocation` (cidade), `time` ("06:00"), `coordinates` (lat/long);
- `price.tokenizedPrice`: preço em pedaços (junte os `value`);
- caronas lotadas aparecem com o texto "Cheio": descarte.

**Página da carona:** `https://www.blablacar.com.br/trip?source=CARPOOLING&id=<id>&requested_seats=1`. O trajeto está em `window["__INFRASTRUCTURE__render"].frontLoadFetchedData[...].result.value.itinerary.legs`. Cada perna tem `type` e `address.primary`. Tipos vistos: `activeStop` (embarque e desembarque do passageiro) e `hiddenStops` (paradas intermediárias escondidas). As coordenadas ficam em `action.coordinates`.

Esses formatos são internos do site e podem mudar. Isole o parsing numa função com testes que usem HTML salvo de exemplo (`tests/fixtures/`), e faça o monitor avisar "não consegui ler o BlaBlaCar, o site pode ter mudado" em vez de quebrar em silêncio.

**Navegador:** use Playwright (`playwright` no `requirements.txt`) com Chrome instalado (`channel="chrome"`) e um perfil persistente próprio em `app/storage/navegador_blablacar/` (no `.gitignore`). Não use o perfil pessoal do Chrome do Gabriel. Requests HTTP diretos provavelmente serão barrados pelo DataDome. Espere de 5 a 20 segundos aleatórios entre páginas, e abra no máximo 10 páginas de carona por verificação.

## Regras de rota (o filtro principal)

Uma carona só é avisada se **todas** valerem:

1. Saída dentro da janela de horário do trecho.
2. O embarque é na cidade de origem. Excepcionalmente, aceite embarque a até 100 km do centro da cidade de origem e marque no aviso "embarque a X km".
3. **Nada antes do embarque:** na página da carona, a primeira perna de `legs` tem que ser o embarque (`activeStop` na cidade de origem). Se houver qualquer parada antes, descarte, a não ser que todas as paradas anteriores estejam a até 100 km da cidade de origem. Motivo: o Gabriel não quer motorista vindo de outra cidade, por causa do risco de atraso.
4. O desembarque é na cidade de destino (até 100 km do centro). Depois do desembarque o motorista pode seguir para qualquer lugar.
5. Tem vaga para 1 passageiro.

Use a distância em linha reta (haversine) com as coordenadas do site e coordenadas fixas das 3 cidades em código.

## Agendamento

- 3 verificações por dia, às **08:00, 13:00 e 19:00**, numa thread em segundo plano iniciada com o servidor (`app/main.py`). Se o PC estava desligado no horário, faça uma verificação ao ligar, desde que a última tenha sido há mais de 4 horas.
- **Em cada verificação, busque a ida e a volta juntas** (ex.: Uberlândia → Ribeirão e Ribeirão → Uberlândia), para aproveitar a mesma sessão de navegador.
- Pule trechos com `status: encontrada` e trechos cuja data já passou. Sem trechos `procurando`, não abra o navegador.
- Comando de voz "procura carona agora" faz uma verificação manual (conta no limite: no máximo 5 verificações por dia no total).

## Avisos

Quando achar carona nova que passa no filtro:

1. **Escrito na tela:** um cartão fixo no HUD (não some sozinho) com dia, horário, trecho, preço, motorista e nota, mais dois botões: "Abrir no BlaBlaCar" (abre o link no navegador padrão via `window.open`) e "Achei minha carona" (marca o trecho como `encontrada`).
2. **Por voz:** o C.Y.N.I.C. fala um resumo curto (ex.: "Achei carona sexta às 15h30 de Uberlândia para Ribeirão, 85 reais"), pela fila de TTS que já existe em `app/main.py`.
3. Se a interface não estiver aberta, guarde o aviso e mostre quando ela conectar.

Hoje cada conexão WebSocket tem sua própria thread de áudio (`motor_de_audicao`). Crie um jeito de mandar avisos para todas as conexões abertas (ex.: um conjunto global de websockets e um `asyncio` loop guardado no startup), com mensagens `{"estado": "aviso_carona", "carona": {...}}`.

**Marcar como encontrada:** pelo botão do cartão, por voz ("achei a carona de sexta", "já tenho carona pra domingo") ou por rota `POST /api/caronas/<id>/encontrada`. Depois disso o trecho não é mais verificado.

## Interface

Um painel "CARONAS" no HUD (pode abrir com a tecla `C`) que mostra os trechos da semana com status, permite marcar e desmarcar trechos (com os padrões pré-marcados) e mostra a hora da última e da próxima verificação. Rotas sugeridas: `GET /api/caronas`, `POST /api/caronas` (salva a semana), `POST /api/caronas/<id>/encontrada`, `POST /api/caronas/verificar`.

## Critério de pronto

- [ ] Testes de unidade para o parsing (busca e página da carona, com HTML de exemplo salvo) e para as regras de rota: carona que começa antes de Uberlândia é descartada; carona que começa em Araguari (cerca de 30 km) é aceita com marcação; carona que segue depois de Ribeirão é aceita.
- [ ] Uma verificação manual real encontra e lista caronas de um dia próximo, respeitando o filtro, sem abrir mais de 10 páginas de carona.
- [ ] O cartão aparece na tela, o C.Y.N.I.C. fala o aviso, e "Achei minha carona" para as verificações desse trecho.
- [ ] Nenhum código clica em "Fazer pedido de reserva" nem acessa páginas de pagamento ou login.
- [ ] CAPTCHA ou bloqueio gera aviso e não quebra o servidor.
- [ ] `docs/guia-completo.md` ganha uma seção "Monitor de caronas" explicando o uso e o risco nos termos do BlaBlaCar.
- [ ] Servidor encerrado ao final dos testes. Commit feito.
