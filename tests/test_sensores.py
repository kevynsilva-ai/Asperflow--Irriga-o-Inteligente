import threading
import unittest
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta

from src.dominio.fonte import FonteMedicao
from src.dominio.leitura import Leitura
from src.dominio.sensor import (Sensor, SensorChuva, SensorTemperatura,
                                SensorUmidadeSolo)
from src.dominio.simulacao import SimuladorTalhao
from src.excecoes import ErroAgro, ErroLeituraSensor

AGORA = datetime(2026, 11, 11, 9, 30, 0)


def relogio_fixo():
    return AGORA


class TestLeitura(unittest.TestCase):
    def test_ida_e_volta_dict(self):
        l = Leitura("S1", "umidade_solo", 42.5, "%", AGORA, "T1")
        self.assertEqual(Leitura.de_dict(l.para_dict()), l)

    def test_leitura_e_imutavel(self):
        l = Leitura("S1", "umidade_solo", 42.5, "%", AGORA)
        with self.assertRaises(FrozenInstanceError):
            l.valor = 1.0  # type: ignore[misc]

    def test_de_dict_incompleto(self):
        with self.assertRaises(KeyError):
            Leitura.de_dict({"sensor_id": "S1"})


class TestSimulador(unittest.TestCase):
    def test_evaporacao_reduz_umidade(self):
        sim = SimuladorTalhao(60.0, semente=1, prob_chuva=0.0)
        for _ in range(20):
            sim.avancar()
        self.assertLess(sim.umidade, 60.0)

    def test_irrigacao_aumenta_umidade(self):
        sim = SimuladorTalhao(40.0, semente=1)
        sim.aplicar_irrigacao(10)
        self.assertAlmostEqual(sim.umidade, 55.0)

    def test_umidade_limitada_a_100(self):
        sim = SimuladorTalhao(95.0, semente=1)
        sim.aplicar_irrigacao(100)
        self.assertEqual(sim.umidade, 100.0)

    def test_chuva_forcada_aumenta_umidade(self):
        sim = SimuladorTalhao(30.0, semente=1, prob_chuva=1.0)
        sim.avancar()
        self.assertGreater(sim.chuva_mm, 0)
        self.assertGreater(sim.umidade, 30.0)

    def test_mesma_semente_mesmo_resultado(self):
        a = SimuladorTalhao(50.0, semente=7)
        b = SimuladorTalhao(50.0, semente=7)
        for _ in range(100):
            a.avancar()
            b.avancar()
        self.assertEqual(a.umidade, b.umidade)

    def test_relogio_simulado_avanca_um_passo_por_tick(self):
        inicio = datetime(2026, 5, 1, 6, 0)
        sim = SimuladorTalhao(50.0, semente=1, passo_minutos=15, inicio=inicio)
        self.assertEqual(sim.agora(), inicio)
        sim.avancar()
        sim.avancar()
        self.assertEqual(sim.agora(), inicio + timedelta(minutes=30))

    def test_simulador_satisfaz_o_protocolo(self):
        self.assertIsInstance(SimuladorTalhao(50.0), FonteMedicao)

    def test_parametros_invalidos(self):
        with self.assertRaises(ValueError):
            SimuladorTalhao(150.0)
        with self.assertRaises(ValueError):
            SimuladorTalhao(50.0).aplicar_irrigacao(-1)


class TestSensores(unittest.TestCase):
    def setUp(self):
        self.sim = SimuladorTalhao(55.0, semente=3, prob_chuva=0.0)

    def test_sensor_e_abstrato(self):
        with self.assertRaises(TypeError):
            Sensor("X", self.sim)  # type: ignore[abstract]

    def test_subclasses_sao_sensores(self):
        for cls in (SensorUmidadeSolo, SensorTemperatura, SensorChuva):
            self.assertTrue(issubclass(cls, Sensor))

    def test_ids_somente_leitura(self):
        s = SensorUmidadeSolo("U1", self.sim, "T1")
        self.assertEqual(s.sensor_id, "U1")
        self.assertEqual(s.talhao_id, "T1")
        with self.assertRaises(AttributeError):
            s.sensor_id = "OUTRO"  # type: ignore[misc]
        with self.assertRaises(AttributeError):
            s.talhao_id = "OUTRO"  # type: ignore[misc]

    def test_str_sensor(self):
        s = SensorUmidadeSolo("U1", self.sim, "T1")
        texto = str(s)
        self.assertIn("U1", texto)
        self.assertIn("umidade_solo", texto)
        self.assertIn("T1", texto)

    def test_umidade_le_valor_do_simulador(self):
        s = SensorUmidadeSolo("U1", self.sim, "T1", relogio=relogio_fixo)
        l = s.ler()
        self.assertEqual(l.valor, 55.0)
        self.assertEqual((l.tipo, l.unidade, l.talhao_id), ("umidade_solo", "%", "T1"))
        self.assertEqual(l.momento, AGORA)

    def test_momento_da_leitura_usa_relogio_simulado(self):
        sim = SimuladorTalhao(55.0, semente=3, prob_chuva=0.0,
                              inicio=datetime(2026, 5, 1, 6, 0))
        s = SensorUmidadeSolo("U1", sim)  # sem relogio explícito
        sim.avancar()
        sim.avancar()
        self.assertEqual(s.ler().momento, datetime(2026, 5, 1, 6, 30))

    def test_sensor_aceita_qualquer_fonte_que_cumpra_o_protocolo(self):
        class FonteFalsa:
            umidade = 33.3
            temperatura = 20.0
            chuva_mm = 0.0

            def agora(self):
                return AGORA

        s = SensorUmidadeSolo("U1", FonteFalsa())
        l = s.ler()
        self.assertEqual((l.valor, l.momento), (33.3, AGORA))

    def test_fonte_invalida_levanta_typeerror(self):
        with self.assertRaises(TypeError):
            SensorUmidadeSolo("U1", object())  # type: ignore[arg-type]

    def test_ler_registra_no_historico(self):
        s = SensorUmidadeSolo("U1", self.sim)
        s.ler()
        s.ler()
        self.assertEqual(len(s.historico), 2)
        self.assertIs(s.ultima_leitura, s.historico[-1])

    def test_ruido_mantem_limites(self):
        sim = SimuladorTalhao(1.0, semente=1, prob_chuva=0.0)
        s = SensorUmidadeSolo("U1", sim, ruido=50.0, semente=9)
        for _ in range(200):
            self.assertTrue(0.0 <= s.ler().valor <= 100.0)

    def test_sensor_chuva_nao_inventa_chuva_com_ruido(self):
        sim = SimuladorTalhao(50.0, semente=1, prob_chuva=0.0)
        s = SensorChuva("C1", sim, ruido=0.5, semente=9)
        for _ in range(200):
            self.assertEqual(s.ler().valor, 0.0)

    def test_temperatura_e_chuva(self):
        self.assertEqual(SensorTemperatura("TE", self.sim).ler().unidade, "°C")
        sim = SimuladorTalhao(30.0, semente=1, prob_chuva=1.0)
        sim.avancar()
        self.assertGreater(SensorChuva("C1", sim).ler().valor, 0)

    def test_sensor_desativado_levanta_erro(self):
        s = SensorUmidadeSolo("U1", self.sim)
        s.desativar()
        with self.assertRaises(ErroLeituraSensor):
            s.ler()
        s.ativar()
        self.assertIsInstance(s.ler(), Leitura)

    def test_falha_simulada_levanta_erro_do_dominio(self):
        s = SensorUmidadeSolo("U1", self.sim, taxa_falha=1.0)
        with self.assertRaises(ErroAgro):
            s.ler()
        self.assertEqual(s.historico, [])

    def test_registrar_thread_safe(self):
        s = SensorUmidadeSolo("U1", self.sim, limite_historico=10_000)

        def trabalho():
            for _ in range(200):
                s.ler()

        ts = [threading.Thread(target=trabalho) for _ in range(8)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(s.historico), 1600)


if __name__ == "__main__":
    unittest.main()
