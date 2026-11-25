# GeoWork

Filtra establecimientos cercanos a las paradas de una línea de colectivo usando OpenStreetMap: consulta Overpass, calcula tiempos/distancias a pie con OSRM y genera un mapa y una interfaz HTML para explorar los resultados.

## Requisitos

- Python 3.10 o superior
- Conexión a internet (Overpass API y servidor de enrutamiento OSRM)

## Instalación

```bash
pip install -r requirements.txt
```

## Uso

```bash
python main.py
```

Opciones:

| Opción | Descripción |
| --- | --- |
| `--config RUTA` | JSON de configuración que se fusiona con `config/default_config.json` |
| `--no-cache` | Ignora las cachés locales de Overpass y OSRM |
| `--bbox-padding METROS` | Padding mínimo alrededor de las paradas (por defecto 300) |
| `--verbose` | Muestra el traceback completo si falla la ejecución |

Ejemplo:

```bash
python main.py --config mi_config.json --bbox-padding 500 --verbose
```

## Configuración

`config/default_config.json` define el área (`area.bbox`), la línea de colectivo (`bus_line_ref`), las categorías OSM a buscar, los umbrales de distancia/tiempo, zonas manuales, overrides y las rutas de salida. Un JSON pasado con `--config` solo necesita contener los valores a sobrescribir.

También se genera `output/editor.html`, un editor web de la configuración.

## Resultados

- `data/raw/`: respuestas crudas y cachés de Overpass/OSRM
- `data/processed/`: establecimientos, candidatos, rechazos y metadatos (JSON y CSV)
- `output/mapa.html`: mapa con los establecimientos clasificados
- `output/interfaz.html`: interfaz de exploración de resultados

Para abrir la interfaz en el navegador:

```bash
python abrir_interfaz.py
```

En Windows también está `abrir_interfaz.bat`.

## Pruebas

```bash
pytest
```
