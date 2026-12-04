"""Testes de para_dict() de Cultura e Talhao - responsável: Bryan."""

import json
import unittest

from src.dominio.cultura import Cultura, Hortalica, Soja
from src.dominio.simulacao import SimuladorTalhao
from src.dominio.talhao import Talhao


class TestParaDict(unittest.TestCase):
    def test_formato_do_dicionario_da_cultura(self):
        self.assertEqual(
            Cultura("Feijão", 58, 72).para_dict(),
            {"tipo": "Cultura", "nome": "Feijão",
             "umidade_minima": 58.0, "umidade_ideal": 72.0})

    def test_subclasses_acrescentam_seus_campos(self):
        self.assertEqual(Soja().para_dict()["ciclo_dias"], 120)
        self.assertEqual(Soja().para_dict()["tipo"], "Soja")
        self.assertEqual(Hortalica().para_dict()["margem"], 5.0)

    def test_formato_e_valores_do_talhao(self):
        sim = SimuladorTalhao(70.0, semente=1)
        dados = Talhao("T1", 2.5, Soja(), sim).para_dict()
        self.assertEqual(set(dados), {"id", "cultura", "area_ha", "umidade"})
        self.assertEqual(dados["id"], "T1")
        self.assertEqual(dados["area_ha"], 2.5)
        self.assertEqual(dados["umidade"], 70.0)
        self.assertEqual(dados["cultura"]["nome"], "Soja")

    def test_umidade_e_none_sem_leitura_e_sem_fonte(self):
        self.assertIsNone(Talhao("T1", 1, Soja()).para_dict()["umidade"])

    def test_resultado_aceito_por_json_dumps(self):
        t = Talhao("T1", 2.5, Hortalica())
        texto = json.dumps(t.para_dict())
        self.assertEqual(json.loads(texto), t.para_dict())


if __name__ == "__main__":
    unittest.main()
