"""Testes de Talhao - responsável: Bryan.

Usam o SimuladorTalhao e os sensores REAIS do projeto, com semente
fixa, então os resultados são sempre os mesmos.
"""

import unittest
from datetime import datetime

from src.dominio.cultura import Hortalica, Soja
from src.dominio.sensor import SensorTemperatura, SensorUmidadeSolo
from src.dominio.simulacao import SimuladorTalhao
from src.dominio.talhao import Talhao
from src.excecoes import ErroLeituraSensor
from src.servicos.politica_limiar import PoliticaPorLimiar
from src.servicos.politica_preditiva import PoliticaPreditiva


def simulador(umidade=60.0):
    return SimuladorTalhao(umidade, semente=1, prob_chuva=0.0)


def talhao_com_sensor(umidade=60.0, cultura=None):
    """Devolve (talhao, simulador, sensor de umidade) ligados entre si."""
    sim = simulador(umidade)
    sensor = SensorUmidadeSolo("U1", sim, talhao_id="T1")
    return Talhao("T1", 2.5, cultura or Soja(), sim, [sensor]), sim, sensor


class TestCriacao(unittest.TestCase):
    def test_cria_talhao_valido(self):
        t = Talhao("T1", 2.5, Soja())
        self.assertEqual(t.id, "T1")
        self.assertEqual(t.area_ha, 2.5)
        self.assertEqual(len(t), 0)

    def test_area_invalida(self):
        with self.assertRaises(ValueError):
            Talhao("T1", 0, Soja())
        with self.assertRaises(TypeError):
            Talhao("T1", "2", Soja())

    def test_cultura_deve_ser_uma_cultura(self):
        with self.assertRaises(TypeError):
            Talhao("T1", 1, "soja")

    def test_fonte_invalida(self):
        with self.assertRaises(TypeError):
            Talhao("T1", 1, Soja(), fonte=object())

    def test_len_conta_sensores(self):
        t, sim, _ = talhao_com_sensor()
        t.adicionar_sensor(SensorTemperatura("TE", sim, talhao_id="T1"))
        self.assertEqual(len(t), 2)
        self.assertEqual(len(t.sensores), 2)

    def test_recusa_sensor_de_outro_talhao(self):
        t = Talhao("T1", 1, Soja())
        intruso = SensorUmidadeSolo("U9", simulador(), talhao_id="T2")
        with self.assertRaises(ValueError):
            t.adicionar_sensor(intruso)


class TestLeituras(unittest.TestCase):
    def test_sem_leituras_devolve_none(self):
        t, _, _ = talhao_com_sensor()
        self.assertIsNone(t.ultima_leitura("umidade_solo"))

    def test_ultima_leitura_acompanha_o_simulador(self):
        t, sim, sensor = talhao_com_sensor()
        for _ in range(3):
            sim.avancar()
            sensor.ler()
        ultima = t.ultima_leitura("umidade_solo")
        self.assertEqual(ultima.valor, round(sim.umidade, 2))

    def test_ultima_leitura_filtra_por_tipo(self):
        t, sim, sensor = talhao_com_sensor()
        t.adicionar_sensor(SensorTemperatura("TE", sim, talhao_id="T1"))
        sensor.ler()
        t.sensores[1].ler()
        self.assertEqual(t.ultima_leitura("temperatura").tipo, "temperatura")

    def test_entre_sensores_vale_o_momento_mais_recente(self):
        sim = simulador()
        antigo = SensorUmidadeSolo(
            "U1", sim, relogio=lambda: datetime(2026, 1, 1, 8, 0))
        novo = SensorUmidadeSolo(
            "U2", sim, relogio=lambda: datetime(2026, 1, 1, 9, 0))
        t = Talhao("T1", 1, Soja(), sim, [novo, antigo])
        antigo.ler()
        novo.ler()
        self.assertEqual(t.ultima_leitura("umidade_solo").sensor_id, "U2")

    def test_historico_devolve_as_n_mais_recentes_em_ordem(self):
        t, sim, sensor = talhao_com_sensor()
        for _ in range(5):
            sim.avancar()
            sensor.ler()
        recentes = t.historico("umidade_solo", 2)
        todas = sensor.historico
        self.assertEqual(recentes, todas[-2:])

    def test_historico_n_invalido(self):
        t, _, _ = talhao_com_sensor()
        with self.assertRaises(ValueError):
            t.historico("umidade_solo", 0)


class TestUmidadeEPoliticas(unittest.TestCase):
    def test_umidade_atual_vem_da_fonte_antes_da_primeira_leitura(self):
        t, _, _ = talhao_com_sensor(umidade=47.0)
        self.assertEqual(t.umidade_atual, 47.0)

    def test_umidade_atual_prefere_a_leitura_do_sensor(self):
        t, sim, sensor = talhao_com_sensor(umidade=60.0)
        sensor.ler()                # mede 60
        sim.aplicar_irrigacao(10)   # o solo muda, mas ninguém mediu
        self.assertEqual(t.umidade_atual, 60.0)

    def test_sem_leitura_e_sem_fonte_levanta_erro(self):
        with self.assertRaises(ErroLeituraSensor):
            Talhao("T1", 1, Soja()).umidade_atual

    def test_historico_umidade_e_lista_de_valores(self):
        t, sim, sensor = talhao_com_sensor()
        for _ in range(3):
            sim.avancar()
            sensor.ler()
        self.assertEqual(len(t.historico_umidade), 3)
        self.assertTrue(all(isinstance(v, float)
                            for v in t.historico_umidade))

    def test_politica_por_limiar_funciona_com_talhao_real(self):
        seco, _, _ = talhao_com_sensor(umidade=40.0)    # soja: mínimo 60
        molhado, _, _ = talhao_com_sensor(umidade=80.0)
        politica = PoliticaPorLimiar()
        self.assertTrue(politica.decidir(seco))
        self.assertFalse(politica.decidir(molhado))

    def test_politica_preditiva_funciona_com_talhao_real(self):
        t, sim, sensor = talhao_com_sensor(umidade=40.0, cultura=Hortalica())
        for _ in range(3):
            sim.avancar()
            sensor.ler()
        self.assertIsInstance(PoliticaPreditiva().decidir(t), bool)


if __name__ == "__main__":
    unittest.main()
