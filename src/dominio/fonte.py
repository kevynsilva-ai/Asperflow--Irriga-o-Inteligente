"""Contrato (Protocol) do que um sensor precisa de uma fonte de medições.

Qualquer objeto com estes membros serve: o SimuladorTalhao, um mock de teste
ou, no futuro, um driver de hardware real. O Sensor não conhece a classe
concreta (inversão de dependência).
"""
from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable


@runtime_checkable
class FonteMedicao(Protocol):
    """Protocolo estrutural que define a interface mínima de uma fonte de dados ambientais."""

    @property
    def umidade(self) -> float: ...

    @property
    def temperatura(self) -> float: ...

    @property
    def chuva_mm(self) -> float: ...

    def agora(self) -> datetime:
        """Horário da própria fonte (simulado ou real)."""
        ...
