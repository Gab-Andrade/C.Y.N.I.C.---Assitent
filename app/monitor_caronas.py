"""Monitor de caronas: lembretes 3x ao dia, abertura das buscas e análise do que a extensão manda.

Fluxo:
1. Às 08:00, 13:00 e 19:00 o C.Y.N.I.C. lembra (tela + voz) de olhar as caronas.
2. O Gabriel diz "abre as caronas" (ou clica): as buscas de ida e volta abrem no navegador dele.
3. A extensão do C.Y.N.I.C. no Chrome lê a página e manda para /api/caronas/busca e /api/caronas/trajeto.
4. Caronas que passam no filtro viram aviso escrito na tela e por voz.
"""
import datetime
import threading
import time
import webbrowser

from app import avisos, caronas

HORARIOS = (8, 13, 19)
MAX_TRAJETOS_POR_BUSCA = 10

_trava = threading.Lock()
_feitos = set()          # lembretes já dados hoje, ex.: "2026-12-18T08"
perguntou_semana = False  # o C.Y.N.I.C. acabou de perguntar quais caronas a pessoa quer


# =================================================================
# PERGUNTA DA SEMANA
# =================================================================
def texto_pergunta_semana():
    return ("Quais caronas você quer esta semana? Sexta à tarde, sábado cedo, domingo à tarde, "
            "as de sempre ou nenhuma?")


def perguntar_semana():
    global perguntou_semana
    perguntou_semana = True
    avisos.avisar({"estado": "caronas_pergunta", "mensagem": texto_pergunta_semana(),
                   "opcoes": [{"id": p["id"], "nome": p["nome"]} for p in caronas.PADROES],
                   "padrao": caronas.PADRAO_DE_SEMPRE},
                  fala=texto_pergunta_semana())


def definir_semana(ids):
    global perguntou_semana
    perguntou_semana = False
    trechos = caronas.definir_semana(ids)
    enviar_estado()
    if not trechos:
        return "Nenhuma carona esta semana, anotado. Menos trabalho para mim."
    nomes = " e ".join(t["nome"].lower() for t in trechos)
    return f"Anotado: vou ficar de olho em {nomes}. Te lembro às 8, 13 e 19 horas."


# =================================================================
# LEMBRETES E BUSCAS
# =================================================================
def enviar_estado():
    avisos.enviar_interface({"estado": "caronas_estado", "caronas": resumo()})


def resumo():
    st = caronas.estado()
    agora = datetime.datetime.now()
    prox = next((h for h in HORARIOS if h > agora.hour), None)
    proxima = f"{prox:02d}:00" if prox is not None else f"amanhã {HORARIOS[0]:02d}:00"
    return {"semana": st["semana"], "definida": bool(st.get("definida")),
            "trechos": st["trechos"], "ultima_verificacao": st.get("ultima_verificacao"),
            "proximo_lembrete": proxima, "buscas": caronas.buscas_pendentes()}


def abrir_buscas():
    """Abre no navegador padrão as buscas de todos os trechos ativos (ida e volta juntas)."""
    buscas = caronas.buscas_pendentes()
    if not buscas:
        if not caronas.semana_definida():
            perguntar_semana()
            return "Você ainda não me disse quais caronas quer esta semana."
        return "Nenhuma carona para procurar: ou você já achou todas, ou os dias já passaram."
    for b in buscas:
        webbrowser.open_new_tab(b["url"])
        time.sleep(1.5)
    caronas.registrar_verificacao()
    enviar_estado()
    return f"Abri {len(buscas)} busca{'s' if len(buscas) > 1 else ''} no navegador. Eu leio e te aviso o que prestar."


def lembrar():
    buscas = caronas.buscas_pendentes()
    if not caronas.semana_definida():
        perguntar_semana()
        return
    if not buscas:
        return
    avisos.avisar({"estado": "caronas_lembrete",
                   "mensagem": "Hora de olhar as caronas. Clique em Abrir buscas ou diga: abre as caronas.",
                   "buscas": buscas},
                  fala="Hora de olhar as caronas. Diga abre as caronas, que eu abro as buscas.")


def _loop_lembretes():
    # No primeiro minuto não lembra de horários que já passaram (evita lembrete ao ligar o PC).
    agora = datetime.datetime.now()
    for h in HORARIOS:
        if h <= agora.hour:
            _feitos.add(f"{agora.date().isoformat()}T{h:02d}")
    while True:
        try:
            agora = datetime.datetime.now()
            for h in HORARIOS:
                chave = f"{agora.date().isoformat()}T{h:02d}"
                if agora.hour == h and chave not in _feitos:
                    _feitos.add(chave)
                    lembrar()
        except Exception as e:
            print(f"[Caronas] erro no lembrete: {e}")
        time.sleep(30)


_perguntou_em = None


def ao_conectar():
    """Na primeira vez no dia em que a interface abre sem a semana definida, pergunta as caronas."""
    global _perguntou_em
    hoje = datetime.date.today()
    enviar_estado()
    if not caronas.semana_definida() and _perguntou_em != hoje:
        _perguntou_em = hoje
        perguntar_semana()


def iniciar():
    threading.Thread(target=_loop_lembretes, daemon=True).start()


# =================================================================
# ANÁLISE DO QUE A EXTENSÃO MANDA
# =================================================================
def analisar_busca(origem, destino, data_iso, dados_busca):
    """Primeiro filtro. Devolve o trecho e as caronas cujo trajeto a extensão deve conferir."""
    trecho = caronas.trecho_da_busca(origem, destino, data_iso)
    if trecho is None:
        return {"trecho": None, "candidatas": [],
                "mensagem": "Essa busca não é de nenhum trecho que você pediu esta semana."}
    try:
        lidas = caronas.ler_busca(dados_busca)
    except caronas.FormatoDesconhecido as e:
        avisos.avisar({"estado": "caronas_erro",
                       "mensagem": f"Não consegui ler o BlaBlaCar (o site pode ter mudado): {e}"})
        return {"trecho": trecho["id"], "candidatas": [], "erro": str(e)}

    candidatas = []
    for carona in lidas:
        ok, _, km = caronas.avaliar_busca(carona, trecho)
        if ok and carona["id"] not in trecho["avisadas"]:
            carona["km_embarque"] = round(km or 0)
            candidatas.append(carona)
    with _trava:
        _candidatas[trecho["id"]] = {c["id"]: c for c in candidatas}
    return {"trecho": trecho["id"], "total": len(lidas),
            "candidatas": [c["id"] for c in candidatas[:MAX_TRAJETOS_POR_BUSCA]]}


_candidatas = {}  # trecho -> {id_carona: dados da busca}


def analisar_trajeto(id_trecho, id_carona, legs):
    """Filtro principal (nada antes do embarque). Se passar, avisa na tela e por voz."""
    trecho = next((t for t in caronas.trechos_ativos() if t["id"] == id_trecho), None)
    with _trava:
        carona = (_candidatas.get(id_trecho) or {}).get(id_carona)
    if trecho is None or carona is None:
        return {"ok": False, "motivo": "trecho ou carona desconhecidos"}
    try:
        paradas = caronas.ler_trajeto({"itinerary": {"legs": legs}})
    except caronas.FormatoDesconhecido as e:
        return {"ok": False, "motivo": str(e)}
    ok, motivo = caronas.avaliar_trajeto(paradas, trecho)
    if ok and caronas.registrar_avisada(id_trecho, id_carona):
        _avisar_carona(trecho, carona)
    return {"ok": ok, "motivo": motivo}


def _avisar_carona(trecho, carona):
    dia = datetime.date.fromisoformat(trecho["data"])
    dias = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
    extra = f", embarque a {carona['km_embarque']} km" if carona.get("km_embarque", 0) > caronas.RAIO_MESMA_CIDADE_KM else ""
    texto = (f"Carona {dias[dia.weekday()]} às {carona['saida_hora']}: {carona['saida_cidade']} → "
             f"{carona['chegada_cidade']}, {carona['preco']}, {carona['motorista']} ({carona['nota']}){extra}.")
    preco_falado = carona["preco"].replace("R$", "").replace(",00", "").strip()
    avisos.avisar(
        {"estado": "aviso_carona", "mensagem": texto,
         "carona": {**carona, "trecho": trecho["id"], "trecho_nome": trecho["nome"],
                    "url": caronas.url_carona(carona["id"])}},
        fala=(f"Achei carona {dias[dia.weekday()]} às {carona['saida_hora'].replace(':', ' e ')}, "
              f"de {carona['saida_cidade']} para {carona['chegada_cidade']}, {preco_falado} reais."))
    print(f"[Caronas] {texto}")


def marcar_encontrada(id_trecho, encontrada=True):
    ok = caronas.marcar_encontrada(id_trecho, encontrada)
    enviar_estado()
    return ok
