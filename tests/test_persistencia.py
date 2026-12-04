import json
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

from src.dominio.leitura import Leitura
from src.excecoes import ErroPersistencia
from src.persistencia.repositorio_json import RepositorioJSON

AGORA = datetime(2026, 11, 11, 9, 30, 0)


class TestPersistencia(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.caminho = Path(self.dir.name) / "dados" / "leituras.jsonl"
        self.repo = RepositorioJSON(self.caminho)
        self.l1 = Leitura("U1", "umidade_solo", 40.0, "%", AGORA, "T1")
        self.l2 = Leitura("TE", "temperatura", 28.5, "°C", AGORA, "T1")

    def _escrever(self, *linhas):
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho.write_text("\n".join(linhas) + "\n", encoding="utf-8")

    CABECALHO = json.dumps({"formato": "asperflow-leituras", "versao": 1})

    def test_salvar_e_carregar(self):
        self.repo.salvar([self.l1, self.l2])
        self.assertEqual(self.repo.carregar(), [self.l1, self.l2])

    def test_formato_e_json_lines_com_cabecalho(self):
        self.repo.salvar([self.l1, self.l2])
        linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(linhas), 3)  # cabeçalho + 2 leituras
        self.assertEqual(json.loads(linhas[0])["versao"], 1)
        self.assertEqual(json.loads(linhas[1])["sensor_id"], "U1")

    def test_arquivo_inexistente_devolve_lista_vazia(self):
        self.assertEqual(self.repo.carregar(), [])

    def test_salvar_lista_vazia(self):
        self.repo.salvar([])
        self.assertEqual(self.repo.carregar(), [])

    def test_adicionar_cria_arquivo_com_cabecalho(self):
        self.repo.adicionar([self.l1])
        primeira = self.caminho.read_text(encoding="utf-8").splitlines()[0]
        self.assertEqual(json.loads(primeira)["formato"], "asperflow-leituras")
        self.assertEqual(self.repo.carregar(), [self.l1])

    def test_adicionar_acumula_sem_regravar_o_arquivo(self):
        self.repo.salvar([self.l1])
        antes = self.caminho.read_text(encoding="utf-8")
        self.repo.adicionar([self.l2])
        depois = self.caminho.read_text(encoding="utf-8")
        self.assertTrue(depois.startswith(antes))  # só acrescentou no fim
        self.assertEqual(self.repo.carregar(), [self.l1, self.l2])

    def test_adicionar_vazio_nao_cria_arquivo(self):
        self.repo.adicionar([])
        self.assertFalse(self.caminho.exists())

    def test_adicionar_em_arquivo_sem_quebra_final(self):
        self.repo.salvar([self.l1])
        texto = self.caminho.read_text(encoding="utf-8").rstrip("\n")
        self.caminho.write_text(texto, encoding="utf-8")
        self.repo.adicionar([self.l2])
        self.assertEqual(self.repo.carregar(), [self.l1, self.l2])

    def test_adicionar_concorrente_nao_corrompe_linhas(self):
        def trabalho(i):
            for _ in range(50):
                self.repo.adicionar([Leitura(f"S{i}", "chuva", 1.0, "mm", AGORA)])

        ts = [threading.Thread(target=trabalho, args=(i,)) for i in range(6)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(self.repo.carregar()), 300)

    def test_versao_desconhecida_e_rejeitada(self):
        self._escrever(json.dumps({"formato": "asperflow-leituras", "versao": 99}))
        with self.assertRaisesRegex(ErroPersistencia, "versão"):
            self.repo.carregar()
        with self.assertRaises(ErroPersistencia):
            self.repo.adicionar([self.l1])  # não anexa em arquivo incompatível

    def test_cabecalho_ausente(self):
        self._escrever(json.dumps(self.l1.para_dict()))
        with self.assertRaises(ErroPersistencia):
            self.repo.carregar()

    def test_linha_corrompida_informa_o_numero(self):
        self._escrever(self.CABECALHO, json.dumps(self.l1.para_dict()),
                       "{ isso nao e json")
        with self.assertRaisesRegex(ErroPersistencia, "linha 3"):
            self.repo.carregar()

    def test_leitura_malformada(self):
        self._escrever(self.CABECALHO, json.dumps({"sensor_id": "U1"}))
        with self.assertRaisesRegex(ErroPersistencia, "linha 2"):
            self.repo.carregar()

    def test_linha_que_nao_e_objeto(self):
        self._escrever(self.CABECALHO, "[1, 2, 3]")
        with self.assertRaises(ErroPersistencia):
            self.repo.carregar()

    def test_caminho_impossivel_levanta_erro(self):
        arquivo = Path(self.dir.name) / "arquivo"
        arquivo.write_text("x")
        repo = RepositorioJSON(arquivo / "filho" / "x.jsonl")
        with self.assertRaises(ErroPersistencia):
            repo.salvar([self.l1])
        with self.assertRaises(ErroPersistencia):
            repo.adicionar([self.l1])


if __name__ == "__main__":
    unittest.main()
