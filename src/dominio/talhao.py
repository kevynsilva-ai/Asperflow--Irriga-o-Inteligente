"""Talhao: área da lavoura com uma cultura e sensores.  Responsável: Bryan.

Relações:
    - cultura: ASSOCIAÇÃO (o talhão usa uma Cultura, que existe sozinha).
    - sensores: AGREGAÇÃO (os sensores existem fora do talhão).
    - fonte: o ambiente simulado (SimuladorTalhao) que dá a umidade real.
    - A Fazenda COMPÕE os talhões (ciclo de vida dependente dela).

O Talhao NÃO guarda a umidade: o dono do estado físico é o simulador
(decisão D1). O talhão só consulta o que os sensores mediram.

Contrato exposto para as políticas e para a Fazenda:
    cultura, sensores, umidade_atual, historico_umidade,
    ultima_leitura(tipo), historico(tipo, n).
"""

from __future__ import annotations

from typing import Any, Iterable

from src.dominio.cultura import Cultura
from src.dominio.fonte import FonteMedicao
from src.dominio.leitura import Leitura
from src.dominio.sensor import Sensor, SensorUmidadeSolo
from src.excecoes import ErroLeituraSensor

# Evita escrever o texto "umidade_solo" à mão em mais de um lugar.
TIPO_UMIDADE = SensorUmidadeSolo.TIPO


class Talhao:
    """Área da lavoura que tem uma cultura e sensores.

    A umidade que as políticas veem (``umidade_atual``) é a MEDIDA pelos
    sensores. Se ainda não houve nenhuma medição, usa a fonte (simulador),
    quando existe.
    """

    def __init__(self, id_talhao: str, area_ha: float, cultura: Cultura,
                 fonte: FonteMedicao | None = None,
                 sensores: Iterable[Sensor] | None = None) -> None:
        if not isinstance(id_talhao, str) or not id_talhao.strip():
            raise ValueError("id do talhão não pode ser vazio")
        if not isinstance(cultura, Cultura):
            raise TypeError(
                f"cultura deve ser uma Cultura, recebeu {cultura!r}")
        if fonte is not None and not isinstance(fonte, FonteMedicao):
            raise TypeError("fonte deve implementar FonteMedicao")
        self.id = id_talhao.strip()
        self._area_ha = 0.0
        self.area_ha = area_ha
        self._cultura = cultura
        self._fonte = fonte
        self._sensores: list[Sensor] = []
        for sensor in sensores or []:
            self.adicionar_sensor(sensor)

    # --- propriedades ---------------------------------------------------

    @property
    def area_ha(self) -> float:
        """Área em hectares (sempre maior que zero)."""
        return self._area_ha

    @area_ha.setter
    def area_ha(self, valor: float) -> None:
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise TypeError(f"area_ha deve ser um número, recebeu {valor!r}")
        if valor <= 0:
            raise ValueError(f"area_ha deve ser maior que 0, recebeu {valor}")
        self._area_ha = float(valor)

    @property
    def cultura(self) -> Cultura:
        """Cultura plantada (somente leitura)."""
        return self._cultura

    @property
    def sensores(self) -> tuple[Sensor, ...]:
        """Sensores do talhão. Tupla: não dá para alterar por fora."""
        return tuple(self._sensores)

    # --- sensores -------------------------------------------------------

    def adicionar_sensor(self, sensor: Sensor) -> None:
        """Associa um sensor ao talhão.

        Recusa sensor que já pertence a OUTRO talhão, para não misturar
        leituras de áreas diferentes.
        """
        dono = getattr(sensor, "talhao_id", None)
        if dono is not None and dono != self.id:
            raise ValueError(
                f"sensor {sensor.sensor_id} pertence ao talhão {dono}, "
                f"não ao {self.id}")
        self._sensores.append(sensor)

    def __len__(self) -> int:
        """Número de sensores. Atenção: talhão sem sensores é "falso"."""
        return len(self._sensores)

    # --- leituras -------------------------------------------------------

    def _leituras_do_tipo(self, tipo: str) -> list[Leitura]:
        """Leituras de todos os sensores do tipo, da mais antiga à nova."""
        leituras = [leitura
                    for sensor in self._sensores
                    for leitura in sensor.historico
                    if leitura.tipo == tipo]
        return sorted(leituras, key=lambda leitura: leitura.momento)

    def ultima_leitura(self, tipo: str) -> Leitura | None:
        """Leitura mais recente do tipo, ou None se não houver nenhuma."""
        leituras = self._leituras_do_tipo(tipo)
        return leituras[-1] if leituras else None

    def historico(self, tipo: str, n: int) -> list[Leitura]:
        """As ``n`` leituras mais recentes do tipo, da mais antiga à nova."""
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise ValueError(f"n deve ser um inteiro positivo, recebeu {n!r}")
        return self._leituras_do_tipo(tipo)[-n:]

    # --- o que as políticas de irrigação consultam ----------------------

    @property
    def umidade_atual(self) -> float:
        """Umidade do solo (%): a última medida pelos sensores.

        Sem nenhuma medição, usa a fonte (simulador), se houver.
        Levanta ErroLeituraSensor se não houver de onde tirar o valor.
        """
        leitura = self.ultima_leitura(TIPO_UMIDADE)
        if leitura is not None:
            return leitura.valor
        if self._fonte is not None:
            return self._fonte.umidade
        raise ErroLeituraSensor(
            f"talhão {self.id} não tem leitura de umidade nem fonte")

    @property
    def historico_umidade(self) -> list[float]:
        """Valores de umidade medidos, da mais antiga à mais nova."""
        return [leitura.valor
                for leitura in self._leituras_do_tipo(TIPO_UMIDADE)]

    # --- apresentação e serialização ------------------------------------

    def para_dict(self) -> dict[str, Any]:
        """Dicionário compatível com json.dumps.

        ``umidade`` é None quando ainda não há de onde ler o valor.
        """
        try:
            umidade: float | None = self.umidade_atual
        except ErroLeituraSensor:
            umidade = None
        return {
            "id": self.id,
            "cultura": self._cultura.para_dict(),
            "area_ha": self.area_ha,
            "umidade": umidade,
        }

    def __str__(self) -> str:
        return (f"Talhão {self.id}: {self._cultura.nome}, "
                f"{self.area_ha:g} ha, {len(self)} sensor(es)")

    def __repr__(self) -> str:
        return (f"Talhao(id_talhao={self.id!r}, area_ha={self.area_ha!r}, "
                f"cultura={self._cultura!r})")
