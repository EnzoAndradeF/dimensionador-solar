import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "frontend"))

from compatibilidade import avaliar_compatibilidade, buscar_compativeis


def painel(id_, potencia=550, voc=49.0, vmp=41.0, imp=13.4, isc=14.0):
    return {
        "id": id_,
        "sku": f"SKU-{id_}",
        "fabricante": "Teste",
        "modelo": f"Modelo {id_}",
        "potencia_wp": potencia,
        "voc_v": voc,
        "vmp_v": vmp,
        "imp_a": imp,
        "isc_a": isc,
        "disponivel": True,
    }


class TestCompatibilidade(unittest.TestCase):
    def setUp(self):
        self.base = painel(1)

    def test_candidato_dentro_dos_criterios_e_compativel(self):
        candidato = painel(2, potencia=560, voc=49.5, vmp=41.4, imp=13.5, isc=14.2)
        self.assertTrue(avaliar_compatibilidade(self.base, candidato)["compativel"])

    def test_isc_menor_ou_igual_inviabiliza(self):
        candidato = painel(2, isc=14.0)
        resultado = avaliar_compatibilidade(self.base, candidato)
        self.assertFalse(resultado["criterios"]["isc"])
        self.assertFalse(resultado["compativel"])

    def test_busca_ampla_exclui_base_e_incompativeis_e_ordena(self):
        perto = painel(2, potencia=555, isc=14.1)
        longe = painel(3, potencia=600, voc=51.0, vmp=42.5, imp=14.0, isc=14.5)
        incompativel = painel(4, potencia=700, isc=15.0)

        resultado = buscar_compativeis(
            self.base, [self.base, longe, incompativel, perto]
        )

        self.assertEqual([r["painel"]["id"] for r in resultado], [2, 3])

    def test_painel_com_dado_faltante_e_ignorado_na_busca(self):
        incompleto = painel(2, isc=None)
        compativel = painel(3, isc=14.2)
        resultado = buscar_compativeis(self.base, [incompleto, compativel])
        self.assertEqual([r["painel"]["id"] for r in resultado], [3])
        self.assertFalse(
            avaliar_compatibilidade(self.base, incompleto)["compativel"]
        )

    def test_busca_ampla_sem_resultado(self):
        self.assertEqual(buscar_compativeis(self.base, [self.base]), [])


if __name__ == "__main__":
    unittest.main()
