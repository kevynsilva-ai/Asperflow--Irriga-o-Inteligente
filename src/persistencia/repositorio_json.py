"""Persistência das leituras em arquivo JSON Lines (um JSON por linha).

Formato do arquivo:
    {"formato": "asperflow-leituras", "versao": 1}      <- cabeçalho
    {"sensor_id": "U1", "tipo": "umidade_solo", ...}    <- uma leitura por linha
    {"sensor_id": "TE", "tipo": "temperatura", ...}

Vantagem: adicionar() só acrescenta linhas ao final (custo constante), sem
reler nem regravar o arquivo inteiro.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Iterable, List, Union

from src.dominio.leitura import Leitura
from src.excecoes import ErroPersistencia


class RepositorioJSON:
    """Repositório thread-safe para persistência de leituras em formato JSON Lines."""

    FORMATO = "asperflow-leituras"
    VERSAO = 1

    def __init__(self, caminho: Union[str, Path]) -> None:
        self._caminho = Path(caminho)
        self._lock = threading.RLock()

    @property
    def caminho(self) -> Path:
        return self._caminho

    # ---- escrita ---------------------------------------------------------
    def salvar(self, leituras: Iterable[Leitura]) -> None:
        """Substitui o arquivo. Escreve em um temporário e renomeia, para
        nunca deixar o arquivo pela metade."""
        try:
            linhas = [self._cabecalho()] + [self._linha(l) for l in leituras]
        except (TypeError, ValueError) as e:
            raise ErroPersistencia(f"Leitura não serializável: {e}") from e
        temporario = self._caminho.with_name(self._caminho.name + ".tmp")
        with self._lock:
            try:
                self._caminho.parent.mkdir(parents=True, exist_ok=True)
                with open(temporario, "w", encoding="utf-8") as arq:
                    arq.write("\n".join(linhas) + "\n")
                os.replace(temporario, self._caminho)
            except OSError as e:
                raise ErroPersistencia(
                    f"Não foi possível salvar em {self._caminho}: {e}") from e

    def adicionar(self, novas: Iterable[Leitura]) -> None:
        """Acrescenta leituras ao final do arquivo, sem relê-lo por inteiro.
        Cria o arquivo (com cabeçalho) se ele ainda não existir."""
        try:
            linhas = [self._linha(l) for l in novas]
        except (TypeError, ValueError) as e:
            raise ErroPersistencia(f"Leitura não serializável: {e}") from e
        if not linhas:
            return
        with self._lock:
            try:
                self._caminho.parent.mkdir(parents=True, exist_ok=True)
                prefixo = ""
                if not self._caminho.exists() or self._caminho.stat().st_size == 0:
                    linhas.insert(0, self._cabecalho())
                else:
                    self._conferir_cabecalho_existente()
                    if not self._termina_em_quebra_de_linha():
                        prefixo = "\n"  # arquivo cortado/editado à mão
                with open(self._caminho, "a", encoding="utf-8") as arq:
                    arq.write(prefixo + "\n".join(linhas) + "\n")
            except OSError as e:
                raise ErroPersistencia(
                    f"Não foi possível gravar em {self._caminho}: {e}") from e

    # ---- leitura ---------------------------------------------------------
    def carregar(self) -> List[Leitura]:
        """Lê todas as leituras. Arquivo inexistente ou vazio -> []."""
        leituras: List[Leitura] = []
        with self._lock:
            if not self._caminho.exists():
                return []
            cabecalho_lido = False
            try:
                with open(self._caminho, "r", encoding="utf-8") as arq:
                    for numero, bruta in enumerate(arq, start=1):
                        texto = bruta.strip()
                        if not texto:
                            continue
                        if not cabecalho_lido:
                            self._verificar_cabecalho(texto, numero)
                            cabecalho_lido = True
                            continue
                        leituras.append(self._interpretar(texto, numero))
            except (OSError, UnicodeDecodeError) as e:
                raise ErroPersistencia(
                    f"Não foi possível ler {self._caminho}: {e}") from e
        return leituras

    # ---- internos --------------------------------------------------------
    def _cabecalho(self) -> str:
        return json.dumps({"formato": self.FORMATO, "versao": self.VERSAO})

    @staticmethod
    def _linha(leitura: Leitura) -> str:
        return json.dumps(leitura.para_dict(), ensure_ascii=False)

    def _verificar_cabecalho(self, texto: str, numero: int) -> None:
        try:
            cab = json.loads(texto)
        except json.JSONDecodeError as e:
            raise ErroPersistencia(
                f"{self._caminho}: linha {numero} (cabeçalho) não é JSON "
                f"válido: {e}") from e
        if not isinstance(cab, dict) or cab.get("formato") != self.FORMATO:
            raise ErroPersistencia(
                f"{self._caminho}: cabeçalho ausente ou de outro formato")
        if cab.get("versao") != self.VERSAO:
            raise ErroPersistencia(
                f"{self._caminho}: versão {cab.get('versao')!r} não suportada "
                f"(esperada {self.VERSAO})")

    def _interpretar(self, texto: str, numero: int) -> Leitura:
        try:
            return Leitura.de_dict(json.loads(texto))
        except json.JSONDecodeError as e:  # antes de ValueError (é subclasse)
            raise ErroPersistencia(
                f"{self._caminho}: linha {numero} não é JSON válido: {e}") from e
        except (KeyError, TypeError, ValueError, AttributeError) as e:
            raise ErroPersistencia(
                f"{self._caminho}: linha {numero} é uma leitura malformada: "
                f"{e!r}") from e

    def _conferir_cabecalho_existente(self) -> None:
        with open(self._caminho, "r", encoding="utf-8") as arq:
            self._verificar_cabecalho(arq.readline().strip(), 1)

    def _termina_em_quebra_de_linha(self) -> bool:
        with open(self._caminho, "rb") as arq:
            arq.seek(-1, os.SEEK_END)
            return arq.read(1) == b"\n"
