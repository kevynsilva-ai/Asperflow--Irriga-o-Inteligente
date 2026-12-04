"""Simulação do ambiente de um talhão (umidade do solo, temperatura, chuva).

Um laço/thread de simulação chama avancar() a cada "tick"; os sensores apenas
LEEM os valores. A irrigação entra por aplicar_irrigacao(mm), que será usada
pela BombaIrrigacao/SessaoIrrigacao.
"""
from __future__ import annotations

import math
import random
import threading
from datetime import datetime, timedelta
from typing import Optional

FATOR_CHUVA = 1.8        # pontos de umidade (%) ganhos por mm de chuva
FATOR_IRRIGACAO = 1.5    # pontos de umidade (%) ganhos por mm irrigado


class SimuladorTalhao:
    """Simula de forma determinística e thread-safe as variáveis ambientais
    (umidade do solo, temperatura, chuva) e o relógio simulado de um talhão."""

    def __init__(self, umidade_inicial: float = 60.0,
                 semente: Optional[int] = None,
                 passo_minutos: int = 15,
                 prob_chuva: float = 0.02,
                 inicio: datetime = datetime(2026, 1, 1, 8, 0)) -> None:
        if not 0.0 <= umidade_inicial <= 100.0:
            raise ValueError("umidade_inicial deve estar entre 0 e 100")
        if passo_minutos <= 0:
            raise ValueError("passo_minutos deve ser positivo")
        if not 0.0 <= prob_chuva <= 1.0:
            raise ValueError("prob_chuva deve estar entre 0 e 1")
        self._rng = random.Random(semente)
        self._lock = threading.RLock()
        self._passo = passo_minutos
        self._prob_chuva = prob_chuva
        self._momento = inicio
        self._umidade = float(umidade_inicial)
        self._chuva_mm = 0.0
        self._passos_chuva_restantes = 0
        self._temperatura = self._calcular_temperatura()

    # ---- leitura (usada pelos sensores) ---------------------------------
    @property
    def umidade(self) -> float:
        with self._lock:
            return self._umidade

    @property
    def temperatura(self) -> float:
        with self._lock:
            return self._temperatura

    @property
    def chuva_mm(self) -> float:
        """Chuva (mm) ocorrida no último passo da simulação."""
        with self._lock:
            return self._chuva_mm

    def agora(self) -> datetime:
        """Horário SIMULADO atual (avança passo_minutos a cada avancar())."""
        with self._lock:
            return self._momento

    # ---- dinâmica --------------------------------------------------------
    def _calcular_temperatura(self) -> float:
        hora = self._momento.hour + self._momento.minute / 60.0
        # máxima por volta das 15h, mínima por volta das 3h
        base = 24.0 + 8.0 * math.sin(2 * math.pi * (hora - 9.0) / 24.0)
        if self._passos_chuva_restantes > 0:
            base -= 3.0
        return base

    def avancar(self) -> None:
        """Avança um passo: chuva, evaporação e temperatura."""
        with self._lock:
            if self._passos_chuva_restantes > 0:
                self._chuva_mm = self._rng.uniform(0.5, 3.0)
                self._passos_chuva_restantes -= 1
            elif self._rng.random() < self._prob_chuva:
                self._passos_chuva_restantes = self._rng.randint(2, 8)
                self._chuva_mm = self._rng.uniform(0.5, 3.0)
            else:
                self._chuva_mm = 0.0

            self._momento += timedelta(minutes=self._passo)
            self._temperatura = self._calcular_temperatura()

            evaporacao = (0.05 + 0.012 * max(0.0, self._temperatura - 15.0)) \
                * (self._passo / 15.0)
            ganho = self._chuva_mm * FATOR_CHUVA
            self._umidade = self._limitar(self._umidade + ganho - evaporacao)

    def aplicar_irrigacao(self, mm: float) -> None:
        """Soma água ao solo (chamado pela bomba durante uma sessão)."""
        if mm < 0:
            raise ValueError("mm de irrigação não pode ser negativo")
        with self._lock:
            self._umidade = self._limitar(self._umidade + mm * FATOR_IRRIGACAO)

    @staticmethod
    def _limitar(valor: float) -> float:
        return max(0.0, min(100.0, valor))
