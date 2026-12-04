# UML v2 (Bryan)

Cole o bloco em https://mermaid.live para ver e exportar a imagem (PNG/SVG).
Baseado no código atual do repositório. Itens marcados como "planejado"
ainda são esqueleto (Fazenda, Controlador): atualize quando entrarem.

```mermaid
classDiagram
    direction TB

    class Cultura {
        +str nome
        +float umidade_minima
        +float umidade_ideal
        +limiar_irrigacao() float
        +precisa_irrigar(umidade_atual) bool
        +para_dict() dict
    }
    class CulturaGraos {
        +int ciclo_dias
    }
    class Soja
    class Milho
    class Hortalica {
        +float margem
        +limiar_irrigacao() float
    }
    Cultura <|-- CulturaGraos
    CulturaGraos <|-- Soja
    CulturaGraos <|-- Milho
    Cultura <|-- Hortalica

    class Talhao {
        +str id
        +float area_ha
        +float umidade_atual
        +list historico_umidade
        +adicionar_sensor(sensor)
        +ultima_leitura(tipo) Leitura
        +historico(tipo, n) list
        +para_dict() dict
    }
    Talhao --> Cultura : usa
    Talhao o-- Sensor : agrega
    Talhao --> FonteMedicao : consulta

    class FonteMedicao {
        <<interface>>
        +umidade
        +temperatura
        +chuva_mm
        +agora() datetime
    }
    class SimuladorTalhao {
        +avancar()
        +aplicar_irrigacao(mm)
    }
    FonteMedicao <|.. SimuladorTalhao

    class Sensor {
        <<abstract>>
        +ler() Leitura
        +registrar(leitura)
        +historico list
    }
    class SensorUmidadeSolo
    class SensorTemperatura
    class SensorChuva
    Sensor <|-- SensorUmidadeSolo
    Sensor <|-- SensorTemperatura
    Sensor <|-- SensorChuva
    Sensor --> FonteMedicao : mede
    Sensor ..> Leitura : cria

    class Leitura {
        <<imutável>>
        +str sensor_id
        +str tipo
        +float valor
        +datetime momento
        +para_dict() dict
    }

    class PoliticaIrrigacao {
        <<interface>>
        +decidir(talhao) bool
    }
    class PoliticaPorLimiar
    class PoliticaPreditiva
    PoliticaIrrigacao <|.. PoliticaPorLimiar
    PoliticaIrrigacao <|.. PoliticaPreditiva
    PoliticaIrrigacao ..> Talhao : consulta

    class BombaIrrigacao {
        +ligar()
        +desligar()
        +bombeamento(minutos)
    }
    class RepositorioJSON {
        +salvar(leituras)
        +adicionar(leituras)
        +carregar() list
    }
    RepositorioJSON ..> Leitura : grava

    class Fazenda {
        <<planejado>>
    }
    Fazenda *-- Talhao : compõe
    Fazenda o-- BombaIrrigacao : agrega

    class ErroAgro
    ErroAgro <|-- ErroLeituraSensor
    ErroAgro <|-- ErroBombaIndisponivel
    ErroAgro <|-- ErroCotaExcedida
    ErroAgro <|-- ErroPersistencia
```
