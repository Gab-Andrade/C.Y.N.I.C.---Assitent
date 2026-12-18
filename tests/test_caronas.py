"""Testes do filtro de caronas. Rodar: .\\.venv\\Scripts\\python.exe -m unittest discover tests"""
import datetime
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from app import caronas as c

UDI = {"latitude": -18.917963, "longitude": -48.260233}
RP = {"latitude": -21.225676, "longitude": -47.836577}
ARAGUARI = {"latitude": -18.6486, "longitude": -48.1934}      # ~30 km de Uberlândia
UBERABA = {"latitude": -19.7472, "longitude": -47.9381}       # ~100 km+ de Uberlândia
GOIANIA = {"latitude": -16.6869, "longitude": -49.2648}


def item(tipo, saida, hora, coord_saida, chegada="Ribeirão Preto", coord_chegada=RP, id_="x1"):
    return {
        "type": tipo,
        "multimodalId": {"source": "CARPOOLING", "id": id_},
        "travelDetails": {
            "itinerary": {
                "departure": {"primaryLocation": saida, "time": hora, "coordinates": coord_saida},
                "arrival": {"primaryLocation": chegada, "time": "20:00", "coordinates": coord_chegada},
            },
            "provider": {"profiles": [{"type": "DRIVER", "name": "Mariana", "rating": "4,9"}]},
        },
        "price": {"tokenizedPrice": [{"value": "R$ "}, {"value": "80"}, {"value": ",00"}]},
    }


def busca(*itens):
    return {"value": {"resultsContent": {"searchItems": [{"type": "SUMMARY_HEADER"}, *itens]}}}


def leg(tipo, cidade=None, coord=None):
    d = {"type": tipo}
    if cidade:
        d["address"] = {"primary": cidade}
    if coord:
        d["action"] = {"type": "EMBEDDED_MAP", "coordinates": coord}
    return d


TRECHO = {"id": "sex-ida", "origem": "Uberlândia", "destino": "Ribeirão Preto",
          "inicio": "15:00", "fim": "17:00"}


class TestLeitura(unittest.TestCase):
    def test_busca_ignora_lotadas_e_onibus(self):
        onibus = item("TRIP", "Uberlândia", "15:30", UDI, id_="bus")
        onibus["multimodalId"]["source"] = "PRO_PARTNER"
        dados = busca(item("TRIP", "Uberlândia", "15:30", UDI, id_="ok"),
                      item("FULL_TRIP", "Uberlândia", "15:30", UDI, id_="cheia"), onibus)
        lidas = c.ler_busca(dados)
        self.assertEqual([x["id"] for x in lidas], ["ok"])
        self.assertEqual(lidas[0]["preco"], "R$ 80,00")
        self.assertEqual(lidas[0]["motorista"], "Mariana")

    def test_formato_desconhecido(self):
        with self.assertRaises(c.FormatoDesconhecido):
            c.ler_busca({"value": {}})
        with self.assertRaises(c.FormatoDesconhecido):
            c.ler_trajeto({})


class TestFiltro(unittest.TestCase):
    def avaliar(self, saida, hora, coord):
        return c.avaliar_busca(c.ler_busca(busca(item("TRIP", saida, hora, coord)))[0], TRECHO)

    def test_horario(self):
        self.assertTrue(self.avaliar("Uberlândia", "16:00", UDI)[0])
        self.assertFalse(self.avaliar("Uberlândia", "14:59", UDI)[0])
        self.assertFalse(self.avaliar("Uberlândia", "17:01", UDI)[0])

    def test_embarque_em_araguari_aceito_com_distancia(self):
        ok, _, km = self.avaliar("Araguari", "16:00", ARAGUARI)
        self.assertTrue(ok)
        self.assertTrue(20 < km < 40)

    def test_embarque_longe_recusado(self):
        self.assertFalse(self.avaliar("Goiânia", "16:00", GOIANIA)[0])

    def test_motorista_que_comeca_antes_e_descartado(self):
        paradas = c.ler_trajeto({"itinerary": {"legs": [
            leg("inactiveStop", "Goiânia", GOIANIA), leg("activeStop", "Uberlândia", UDI),
            leg("activeStop", "Ribeirão Preto", RP)]}})
        ok, motivo = c.avaliar_trajeto(paradas, TRECHO)
        self.assertFalse(ok)
        self.assertIn("Goiânia", motivo)

    def test_parada_antes_a_menos_de_100km_aceita(self):
        paradas = c.ler_trajeto({"itinerary": {"legs": [
            leg("inactiveStop", "Araguari", ARAGUARI), leg("activeStop", "Uberlândia", UDI),
            leg("activeStop", "Ribeirão Preto", RP)]}})
        self.assertTrue(c.avaliar_trajeto(paradas, TRECHO)[0])

    def test_seguir_depois_do_destino_e_aceito(self):
        paradas = c.ler_trajeto({"itinerary": {"legs": [
            leg("activeStop", "Uberlândia", UDI), leg("hiddenStops"),
            leg("activeStop", "Ribeirão Preto", RP), leg("inactiveStop", "São Paulo")]}})
        self.assertTrue(c.avaliar_trajeto(paradas, TRECHO)[0])


class TestSemana(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(c, "ARQUIVO", Path(self.tmp.name) / "caronas.json")
        self.p.start()
        self.hoje = datetime.date(2026, 12, 16)  # quarta

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_definir_e_encontrar(self):
        self.assertFalse(c.semana_definida(self.hoje))
        trechos = c.definir_semana(["sex-ida", "dom-volta"], self.hoje)
        self.assertEqual([t["data"] for t in trechos], ["2026-12-18", "2026-12-20"])
        self.assertEqual(len(c.buscas_pendentes(self.hoje)), 2)
        self.assertTrue(c.registrar_avisada("sex-ida", "abc"))
        self.assertFalse(c.registrar_avisada("sex-ida", "abc"))
        c.marcar_encontrada("sex-ida")
        self.assertEqual([t["id"] for t in c.trechos_ativos(self.hoje)], ["dom-volta"])
        self.assertIsNotNone(c.trecho_da_busca("Ribeirão Preto", "Uberlândia", "2026-12-20", self.hoje))

    def test_semana_nova_zera(self):
        c.definir_semana(["sex-ida"], self.hoje)
        self.assertFalse(c.semana_definida(self.hoje + datetime.timedelta(days=7)))


if __name__ == "__main__":
    unittest.main()
