"""Leitura: registro imutável de uma medição feita por um sensor."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Leitura:
    """Representa uma medição imutável realizada por um sensor agrícola."""

    sensor_id: str
    tipo: str
    valor: float
    unidade: str
    momento: datetime
    talhao_id: Optional[str] = None

    def para_dict(self) -> Dict[str, Any]:
        """Converte para um dicionário serializável em JSON."""
        return {
            "sensor_id": self.sensor_id,
            "tipo": self.tipo,
            "valor": self.valor,
            "unidade": self.unidade,
            "momento": self.momento.isoformat(),
            "talhao_id": self.talhao_id,
        }

    @classmethod
    def de_dict(cls, dados: Dict[str, Any]) -> "Leitura":
        """Reconstrói uma Leitura. Levanta KeyError/TypeError/ValueError se
        o dicionário estiver incompleto ou malformado."""
        return cls(
            sensor_id=str(dados["sensor_id"]),
            tipo=str(dados["tipo"]),
            valor=float(dados["valor"]),
            unidade=str(dados["unidade"]),
            momento=datetime.fromisoformat(dados["momento"]),
            talhao_id=dados.get("talhao_id"),
        )

    def __str__(self) -> str:
        return (f"[{self.momento:%d/%m %H:%M:%S}] {self.sensor_id} "
                f"({self.tipo}): {self.valor:.2f} {self.unidade}")
