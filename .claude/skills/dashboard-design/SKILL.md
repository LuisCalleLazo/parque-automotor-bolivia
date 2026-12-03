---
name: dashboard-design
description: Sistema visual del dashboard del parque automotor (señalética vial + anuario estadístico). Usar antes de tocar estilos, la cabecera, tarjetas, textos de interfaz o colores de gráficos en src/presentation, para mantener la identidad y no volver a la apariencia genérica.
---

# Diseño del dashboard: señalética vial + anuario estadístico

El tema es el parque de vehículos de Bolivia. La identidad sale de ese mundo: los letreros
de carretera y los anuarios del INE. No es una landing page ni un SaaS.

## Dónde vive

- `src/presentation/dashboard/styles/editorial.css`: toda la CSS (variables en `:root`).
- `src/presentation/dashboard/styles/__init__.py`: colores para Plotly y escalas.
- `src/presentation/dashboard/charts/base.py`: estilo común de figuras.
- `src/presentation/dashboard/components/`: cabecera (`layout.py`), hallazgos y tarjetas (`html.py`).

## Tokens

| Token | Hex | Uso |
| --- | --- | --- |
| Concreto | `#E8EAE6` | Fondo de la app |
| Papel | `#FFFFFF` | Hojas: gráficos, tablas, franja de indicadores |
| Asfalto | `#1D2329` | Texto principal, botón segmentado activo |
| Grafito | `#59626A` | Texto secundario |
| Verde letrero | `#0A5C44` | Cabecera, Eje Troncal, valores positivos |
| Amarillo vía | `#F2C230` | Solo pestaña activa y foco del teclado |
| Ocre | `#9A6B00` | 2011 (nacionalización), avisos suaves |
| Naranja cono | `#B9471A` | Alertas, 2020, valores negativos |
| Azul acero | `#7F9DBB` | "Resto del país" |

- Tipografía: **Overpass** en todo (heredera de la rotulación de carreteras). Títulos 800,
  texto 400–600, cifras tabulares. No añadir una segunda familia ni una serif.
- Escala divergente: naranja ↔ gris ↔ azul (segura para daltonismo). Secuencial: un solo verde.
- Paleta por departamento (`DEPT_PALETTE`): no cambiarla; el color sigue a la entidad.

## Reglas

1. **Un solo elemento llamativo**: la cabecera es un letrero verde de carretera con borde blanco
   interior, con los departamentos con más vehículos como "destinos". Todo lo demás es sobrio.
2. Hojas blancas con borde de 1 px y radio 8 px. **Sin sombras**, sin degradados decorativos.
3. **Sin animaciones de entrada** ni elevación al pasar el cursor. Solo movimiento que responde a
   una acción (abrir "Cómo leer este gráfico", cambiar de pestaña).
4. **Nada de mayúsculas sostenidas** ni antetítulos sobre cada encabezado. Todo en tipo oración.
5. **No unir textos con "·"** ni usar "→" en botones o títulos. Usar comas, dos puntos o paréntesis.
6. Los indicadores van en **una franja** con divisiones, no en tarjetas sueltas.
7. Los hallazgos bajo cada gráfico son **una lista** con un marcador: cuadrado verde (positivo),
   rombo naranja (alerta) o cuadrado gris (neutro). Forma más color, nunca solo color.
8. Los textos describen qué ve la persona, en lenguaje llano; las cifras se calculan
   (`src/application/services/insights_service.py`), nunca se escriben a mano.
9. Si un texto de interfaz menciona un color de gráfico ("la barra ocre"), debe coincidir con la paleta.

## Antes de dar por terminado un cambio visual

- Abrir el dashboard (skill `run-dashboard`) y revisar las cinco pestañas con capturas.
- Comprobar que ningún título de gráfico se corta en las columnas de media anchura.
- `pytest -q` debe seguir pasando.
