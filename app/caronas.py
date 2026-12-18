"""Caronas do BlaBlaCar: trechos da semana, leitura dos resultados e filtro de rota.

O C.Y.N.I.C. só lê e avisa. Nunca pede reserva, nunca faz login e nunca paga.
Os dados chegam da página que o próprio Gabriel abriu no navegador dele.
"""
import datetime
import json
import math
import threading
from urllib.parse import quote

from app.config import STORAGE_DIR

ARQUIVO = STORAGE_DIR / "caronas.json"
_trava = threading.Lock()

# Centro aproximado das cidades (lat, long).
CIDADES = {
    "Uberlândia": (-18.9186, -48.2772),
    "Ribeirão Preto": (-21.1775, -47.8103),
    "São Joaquim da Barra": (-20.5814, -47.8547),
}
APELIDOS = {
    "uberlandia": "Uberlândia", "uberlândia": "Uberlândia", "udi": "Uberlândia",
    "ribeirao": "Ribeirão Preto", "ribeirão": "Ribeirão Preto", "ribeirao preto": "Ribeirão Preto",
    "ribeirão preto": "Ribeirão Preto", "rp": "Ribeirão Preto",
    "sao joaquim": "São Joaquim da Barra", "são joaquim": "São Joaquim da Barra",
    "sao joaquim da barra": "São Joaquim da Barra", "são joaquim da barra": "São Joaquim da Barra",
}

RAIO_EXCECAO_KM = 100   # embarque/paradas anteriores aceitos a até esta distância da cidade
RAIO_MESMA_CIDADE_KM = 20

# Padrões do Gabriel. dia_semana: 0 = segunda ... 6 = domingo.
PADROES = [
    {"id": "sex-ida", "nome": "Sexta ida", "dia_semana": 4, "inicio": "15:00", "fim": "17:00",
     "origem": "Uberlândia", "destino": "Ribeirão Preto"},
    {"id": "sab-ida", "nome": "Sábado ida", "dia_semana": 5, "inicio": "06:00", "fim": "09:00",
     "origem": "Uberlândia", "destino": "Ribeirão Preto"},
    {"id": "dom-volta", "nome": "Domingo volta", "dia_semana": 6, "inicio": "16:00", "fim": "23:59",
     "origem": "Ribeirão Preto", "destino": "Uberlândia"},
]
PADRAO_DE_SEMPRE = ["sex-ida", "dom-volta"]


# =================================================================
# GEOGRAFIA
# =================================================================
def normalizar_cidade(nome):
    if not nome:
        return None
    chave = nome.strip().lower()
    if chave in APELIDOS:
        return APELIDOS[chave]
    for cidade in CIDADES:
        if cidade.lower() == chave:
            return cidade
    return nome.strip()


def distancia_km(a, b):
    """Distância em linha reta (haversine) entre (lat, long) a e b."""
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def km_ate_cidade(coord, cidade):
    if coord is None or cidade not in CIDADES:
        return None
    return distancia_km(coord, CIDADES[cidade])


def _coord(obj):
    """Extrai (lat, long) de {'latitude':..., 'longitude':...}."""
    if not isinstance(obj, dict):
        return None
    try:
        return float(obj["latitude"]), float(obj["longitude"])
    except (KeyError, TypeError, ValueError):
        return None


# =================================================================
# LEITURA DOS DADOS DO BLABLACAR
# (formatos internos do site, conferidos em 17/12/2026; podem mudar)
# =================================================================
class FormatoDesconhecido(Exception):
    """O BlaBlaCar mudou o formato da página."""


def url_busca(origem, destino, data_iso):
    return ("https://www.blablacar.com.br/search?"
            f"fn={quote(origem)}&tn={quote(destino)}&db={data_iso}&seats=1")


def url_carona(id_carona):
    return f"https://www.blablacar.com.br/trip?source=CARPOOLING&id={quote(id_carona)}&requested_seats=1"


def _preco(price):
    try:
        return "".join(p["value"] for p in price["tokenizedPrice"]).strip()
    except (KeyError, TypeError):
        return ""


def ler_busca(dados):
    """Recebe o objeto de busca (window.__INFRASTRUCTURE__cache['/trip/search/...'])
    e devolve as caronas com vaga (ônibus e caronas lotadas ficam de fora)."""
    try:
        itens = dados["value"]["resultsContent"]["searchItems"]
    except (KeyError, TypeError):
        raise FormatoDesconhecido("busca sem value.resultsContent.searchItems")

    caronas = []
    for t in itens:
        if not isinstance(t, dict) or t.get("type") != "TRIP":
            continue  # FULL_TRIP = lotada; cabeçalhos e destaques também ficam de fora
        mid = t.get("multimodalId") or {}
        if mid.get("source") != "CARPOOLING":
            continue
        try:
            it = t["travelDetails"]["itinerary"]
            perfis = (t["travelDetails"].get("provider") or {}).get("profiles") or [{}]
            caronas.append({
                "id": mid["id"],
                "saida_cidade": it["departure"].get("primaryLocation"),
                "saida_hora": it["departure"].get("time"),
                "saida_coord": _coord(it["departure"].get("coordinates")),
                "chegada_cidade": it["arrival"].get("primaryLocation"),
                "chegada_hora": it["arrival"].get("time"),
                "chegada_coord": _coord(it["arrival"].get("coordinates")),
                "preco": _preco(t.get("price")),
                "motorista": perfis[0].get("name", ""),
                "nota": perfis[0].get("rating", ""),
            })
        except (KeyError, TypeError):
            continue
    return caronas


def ler_trajeto(dados_carona):
    """Recebe o valor da página da carona (frontLoadFetchedData[...].result.value)
    e devolve a lista de paradas: [{'tipo', 'cidade', 'coord'}]."""
    try:
        legs = dados_carona["itinerary"]["legs"]
    except (KeyError, TypeError):
        raise FormatoDesconhecido("carona sem itinerary.legs")
    paradas = []
    for leg in legs:
        if not isinstance(leg, dict):
            continue
        endereco = leg.get("address") or {}
        acao = leg.get("action") or {}
        paradas.append({
            "tipo": leg.get("type"),
            "cidade": endereco.get("primary"),
            "coord": _coord(acao.get("coordinates")),
        })
    return paradas


# =================================================================
# FILTRO DE ROTA
# =================================================================
def _hora_min(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def na_janela(hora, inicio, fim):
    try:
        return _hora_min(inicio) <= _hora_min(hora) <= _hora_min(fim)
    except (ValueError, AttributeError):
        return False


def _km_ponto(cidade_lida, coord, cidade_alvo):
    """Distância do ponto até a cidade alvo; 0 se o site já diz que é a própria cidade."""
    if normalizar_cidade(cidade_lida) == cidade_alvo and coord is None:
        return 0.0
    km = km_ate_cidade(coord, cidade_alvo)
    if km is None:
        return 0.0 if normalizar_cidade(cidade_lida) == cidade_alvo else None
    return km


def avaliar_busca(carona, trecho):
    """Primeiro filtro, só com os dados da busca. Devolve (ok, motivo, km_embarque)."""
    if not na_janela(carona["saida_hora"], trecho["inicio"], trecho["fim"]):
        return False, "fora do horário", None
    km_emb = _km_ponto(carona["saida_cidade"], carona["saida_coord"], trecho["origem"])
    if km_emb is None or km_emb > RAIO_EXCECAO_KM:
        return False, "embarque longe da origem", km_emb
    km_des = _km_ponto(carona["chegada_cidade"], carona["chegada_coord"], trecho["destino"])
    if km_des is None or km_des > RAIO_EXCECAO_KM:
        return False, "desembarque longe do destino", km_emb
    return True, "", km_emb


def avaliar_trajeto(paradas, trecho):
    """Regra principal: nada antes do embarque, a não ser a até 100 km da origem.
    Depois do desembarque o motorista pode seguir para qualquer lugar.
    Devolve (ok, motivo)."""
    ativos = [i for i, p in enumerate(paradas) if p["tipo"] == "activeStop"]
    if not ativos:
        return False, "trajeto sem ponto de embarque"
    for p in paradas[:ativos[0]]:
        km = km_ate_cidade(p["coord"], trecho["origem"])
        if km is None or km > RAIO_EXCECAO_KM:
            onde = p.get("cidade") or "outra cidade"
            return False, f"motorista sai antes, de {onde}"
    return True, ""


# =================================================================
# TRECHOS DA SEMANA (salvos em app/storage/caronas.json)
# =================================================================
def semana_de(dia):
    ano, semana, _ = dia.isocalendar()
    return f"{ano}-W{semana:02d}"


def _data_do_dia(dia_semana, hoje):
    segunda = hoje - datetime.timedelta(days=hoje.weekday())
    return segunda + datetime.timedelta(days=dia_semana)


def _ler():
    try:
        with ARQUIVO.open(encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"semana": None, "trechos": [], "ultima_verificacao": None}


def _gravar(dados):
    ARQUIVO.parent.mkdir(parents=True, exist_ok=True)
    with ARQUIVO.open("w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def estado(hoje=None):
    """Estado atual; trechos de semanas passadas são descartados."""
    hoje = hoje or datetime.date.today()
    with _trava:
        dados = _ler()
        if dados.get("semana") != semana_de(hoje):
            dados = {"semana": semana_de(hoje), "trechos": [], "definida": False,
                     "ultima_verificacao": dados.get("ultima_verificacao")}
            _gravar(dados)
        return dados


def semana_definida(hoje=None):
    return bool(estado(hoje).get("definida"))


def definir_semana(ids, hoje=None):
    """Define os trechos da semana a partir dos ids dos PADROES (ex.: ['sex-ida', 'dom-volta'])."""
    hoje = hoje or datetime.date.today()
    trechos = []
    for p in PADROES:
        if p["id"] in ids:
            t = {k: v for k, v in p.items() if k != "dia_semana"}
            t["data"] = _data_do_dia(p["dia_semana"], hoje).isoformat()
            t["status"] = "procurando"
            t["avisadas"] = []
            trechos.append(t)
    with _trava:
        dados = _ler()
        dados.update({"semana": semana_de(hoje), "trechos": trechos, "definida": True})
        _gravar(dados)
    return trechos


def trechos_ativos(hoje=None):
    hoje = hoje or datetime.date.today()
    return [t for t in estado(hoje)["trechos"]
            if t["status"] == "procurando" and t["data"] >= hoje.isoformat()]


def marcar_encontrada(id_trecho, encontrada=True):
    with _trava:
        dados = _ler()
        for t in dados.get("trechos", []):
            if t["id"] == id_trecho:
                t["status"] = "encontrada" if encontrada else "procurando"
                _gravar(dados)
                return True
    return False


def registrar_avisada(id_trecho, id_carona):
    """Marca a carona como já avisada. Devolve False se já tinha sido avisada antes."""
    with _trava:
        dados = _ler()
        for t in dados.get("trechos", []):
            if t["id"] == id_trecho:
                if id_carona in t["avisadas"]:
                    return False
                t["avisadas"].append(id_carona)
                _gravar(dados)
                return True
    return False


def registrar_verificacao(quando=None):
    with _trava:
        dados = _ler()
        dados["ultima_verificacao"] = (quando or datetime.datetime.now()).isoformat(timespec="minutes")
        _gravar(dados)


def buscas_pendentes(hoje=None):
    """URLs a abrir: ida e volta juntas, uma por trecho ativo."""
    return [{"trecho": t["id"], "nome": t["nome"],
             "url": url_busca(t["origem"], t["destino"], t["data"])}
            for t in trechos_ativos(hoje)]


def trecho_da_busca(origem, destino, data_iso, hoje=None):
    """Acha o trecho ativo correspondente a uma busca aberta no navegador."""
    origem, destino = normalizar_cidade(origem), normalizar_cidade(destino)
    for t in trechos_ativos(hoje):
        if t["origem"] == origem and t["destino"] == destino and t["data"] == data_iso:
            return t
    return None
