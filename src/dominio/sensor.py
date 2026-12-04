"""Sensores: classe abstrata Sensor e três subclasses concretas."""
from __future__ import annotations

import math
import random
import threading
from abc import ABC, abstractmethod
from collections import deque
from datetime import datetime
from typing import Callable, Deque, List, Optional, Tuple

from src.excecoes import ErroLeituraSensor
from .fonte import FonteMedicao
from .leitura import Leitura


class Sensor(ABC):
    """Sensor genérico.

    ler()       -> ABSTRATO: cada subclasse sabe medir sua grandeza.
    registrar() -> CONCRETO: guarda a leitura no histórico (thread-safe).
    """

    TIPO: str = "generico"
    UNIDADE: str = ""
    LIMITES: Tuple[float, float] = (-math.inf, math.inf)

    def __init__(self, sensor_id: str, fonte: FonteMedicao,
                 talhao_id: Optional[str] = None, ruido: float = 0.0,
                 taxa_falha: float = 0.0, semente: Optional[int] = None,
                 relogio: Optional[Callable[[], datetime]] = None,
                 limite_historico: int = 1000) -> None:
        if not sensor_id:
            raise ValueError("sensor_id não pode ser vazio")
        if not isinstance(fonte, FonteMedicao):
            raise TypeError("fonte deve implementar FonteMedicao")
        if ruido < 0:
            raise ValueError("ruido não pode ser negativo")
        if not 0.0 <= taxa_falha <= 1.0:
            raise ValueError("taxa_falha deve estar entre 0 e 1")
        self._sensor_id = sensor_id
        self._talhao_id = talhao_id
        self._fonte = fonte
        self._ruido = ruido
        self._taxa_falha = taxa_falha
        self._rng = random.Random(semente)
        # por padrão usa o relógio da própria fonte (horário simulado)
        self._relogio = relogio if relogio is not None else fonte.agora
        self._ativo = True
        self._historico: Deque[Leitura] = deque(maxlen=limite_historico)
        self._lock = threading.Lock()

    # ---- propriedades somente leitura ------------------------------------
    @property
    def sensor_id(self) -> str:
        return self._sensor_id

    @property
    def talhao_id(self) -> Optional[str]:
        return self._talhao_id

    # ---- contrato abstrato -----------------------------------------------
    @abstractmethod
    def ler(self) -> Leitura:
        """Faz uma medição, registra e devolve a Leitura."""

    # ---- comportamento concreto ------------------------------------------
    def registrar(self, leitura: Leitura) -> None:
        with self._lock:
            self._historico.append(leitura)

    @property
    def historico(self) -> List[Leitura]:
        with self._lock:
            return list(self._historico)

    @property
    def ultima_leitura(self) -> Optional[Leitura]:
        with self._lock:
            return self._historico[-1] if self._historico else None

    @property
    def ativo(self) -> bool:
        return self._ativo

    def ativar(self) -> None:
        self._ativo = True

    def desativar(self) -> None:
        self._ativo = False

    # ---- apoio para as subclasses ----------------------------------------
    def _verificar_disponibilidade(self) -> None:
        if not self._ativo:
            raise ErroLeituraSensor(f"Sensor {self._sensor_id} está desativado")
        if self._taxa_falha and self._rng.random() < self._taxa_falha:
            raise ErroLeituraSensor(
                f"Sensor {self._sensor_id} falhou durante a leitura")

    def _com_ruido(self, valor: float) -> float:
        if self._ruido == 0:
            return valor
        return valor + self._rng.gauss(0.0, self._ruido)

    def _finalizar(self, valor: float) -> Leitura:
        if math.isnan(valor) or math.isinf(valor):
            raise ErroLeituraSensor(
                f"Sensor {self._sensor_id} produziu valor inválido")
        minimo, maximo = self.LIMITES
        valor = round(max(minimo, min(maximo, valor)), 2)
        leitura = Leitura(self._sensor_id, self.TIPO, valor, self.UNIDADE,
                          self._relogio(), self._talhao_id)
        self.registrar(leitura)
        return leitura

    def __str__(self) -> str:
        estado = "ativo" if self._ativo else "inativo"
        talhao = self._talhao_id or "sem talhão"
        return f"Sensor {self._sensor_id} [{self.TIPO}] ({talhao}, {estado})"

    def __repr__(self) -> str:
        return f"{type(self).__name__}(id={self._sensor_id!r})"


class SensorUmidadeSolo(Sensor):
    """Sensor que mede a umidade volumétrica do solo em porcentagem (%)."""

    TIPO = "umidade_solo"
    UNIDADE = "%"
    LIMITES = (0.0, 100.0)

    def ler(self) -> Leitura:
        self._verificar_disponibilidade()
        return self._finalizar(self._com_ruido(self._fonte.umidade))


class SensorTemperatura(Sensor):
    """Sensor que mede a temperatura ambiente do talhão em graus Celsius (°C)."""

    TIPO = "temperatura"
    UNIDADE = "°C"
    LIMITES = (-10.0, 60.0)

    def ler(self) -> Leitura:
        self._verificar_disponibilidade()
        return self._finalizar(self._com_ruido(self._fonte.temperatura))


class SensorChuva(Sensor):
    """Pluviômetro digital que mede a precipitação acumulada no passo em milímetros (mm)."""

    TIPO = "chuva"
    UNIDADE = "mm"
    LIMITES = (0.0, 500.0)

    def _com_ruido(self, valor: float) -> float:
        """Evita falso positivo de chuva em tempo seco; aplica ruído apenas
        quando há precipitação real na fonte."""
        if valor <= 0.0:
            return 0.0
        return super()._com_ruido(valor)

    def ler(self) -> Leitura:
        self._verificar_disponibilidade()
        return self._finalizar(self._com_ruido(self._fonte.chuva_mm))
