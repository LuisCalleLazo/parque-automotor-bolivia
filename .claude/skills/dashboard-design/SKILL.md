---
name: dashboard-design
description: Sistema visual del dashboard del parque automotor (tema oscuro de herramienta de trabajo, inspirado en Azure DevOps). Usar antes de tocar estilos, navegación, tarjetas, filtros, textos de interfaz o colores de gráficos en src/presentation, para mantener la identidad y la estructura.
---

# Diseño del dashboard: herramienta de trabajo en tema oscuro

El usuario eligió como referencia la interfaz de Azure DevOps (modo oscuro): navegación
lateral con íconos, barra superior con migas, barra de filtros horizontal, tarjetas con
avatar cuadrado y listas de filas. Se imita la **estructura y el tono**, nunca la marca
(sin logotipos, nombres ni íconos de Microsoft).

## Dónde vive

- `.streamlit/config.toml`: tema base oscuro de Streamlit (widgets, tablas).
- `src/presentation/dashboard/styles/editorial.css`: toda la CSS (variables en `:root`).
- `src/presentation/dashboard/styles/__init__.py`: colores de Plotly, paleta por
  departamento (`DEPT_PALETTE`, líneas) y avatares (`DEPT_AVATAR`, tonos oscuros).
- `src/presentation/dashboard/components/layout.py`: navegación (`PAGES`), barra superior,
  barra de filtros, tarjetas de indicadores y directorio de departamentos.
- `src/presentation/dashboard/components/icons.py`: íconos SVG de trazo propios.

## Estructura de la página

```
┌ barra lateral ───────┐┌ Bolivia / Parque automotor / Vista ─────── Datos hasta 2024 ┐
│ marca                ││ Título de la vista                                          │
│ [PA] proyecto        ││ subtítulo                                                    │
│ ▌Panorama            ││ ┌ filtros: Territorio | Departamentos | Años | Quiebres ┐   │
│  Departamentos       ││ └──────────────────────────────────────────────────────┘   │
│  Modelos             ││ ⤓ Descargar datos filtrados   ⊘ Restablecer filtros        │
│  Galería             ││ [tarjetas con avatar] / [directorio: tarjetas + filas]      │
│  Datos               ││ secciones con gráficos y hallazgos                          │
│ Gestión de datos ▸   ││                                                             │
└──────────────────────┘└─────────────────────────────────────────────────────────────┘
```

- La navegación es un `st.radio` con clave `nav` estilizado como lista (no `st.tabs`).
- Galería y Modelos usan el estudio completo: su barra de filtros se dibuja **oculta**
  (`filterbar_hidden`) solo para que Streamlit conserve el estado de los filtros.
- Los widgets de filtro nunca se desmontan: si una ejecución no dibuja un widget con
  clave, Streamlit recupera un valor viejo. Ocultar con CSS (`*_hidden`), no omitir.
- Valores iniciales por `st.session_state.setdefault`, sin `default=` en los widgets;
  restablecer = **asignar** los valores por defecto (borrar la clave no refresca el navegador).

## Tokens

| Token | Hex | Uso |
| --- | --- | --- |
| Fondo | `#1F1F1F` | Lienzo principal |
| Navegación | `#262626` | Barra lateral; activo `#383838` con borde izquierdo azul |
| Superficie | `#2B2B2B` | Tarjetas, gráficos, directorio |
| Superficie 2 | `#323232` | Barra de filtros |
| Borde | `#3A3A3A` | Separadores de 1 px |
| Texto | `#F0F0F0` / `#C8C8C8` / `#9B9B9B` | Principal / secundario / terciario |
| Acento | `#2F86DB` (`#0F6CBD` en botones) | Selección, acciones, Eje Troncal |
| Enlace | `#6CB4F5` | Enlaces e "Cómo leer este gráfico" |
| Estado | `#6CCB5F` / `#F7A23C` / `#F1707B` | Positivo / alerta / error |

- Tipografía del sistema: **Segoe UI** (con alternativas del sistema). Títulos 600, sin mayúsculas sostenidas.
- Radios de 2–4 px; sombra mínima de elevación solo en tarjetas (como Fluent), nada de degradados.
- Avatares: cuadrados de 32–36 px, texto blanco. Indicadores: ícono SVG; departamentos:
  iniciales con su tono de `DEPT_AVATAR` (el mismo tono que su línea en los gráficos).
- Gráficos: fondo transparente sobre la superficie, rejilla `#383838`, texto claro.
  Divergente naranja ↔ gris oscuro ↔ azul; secuencial azul. Los extremos no pasan de un
  tono medio para que el texto blanco de las celdas siga siendo legible.

## Reglas

1. Tipo oración en todo; sin "·" para unir textos ni "→" en botones.
2. Cada vista: migas + título + subtítulo de una línea que diga qué se ve en ella.
3. Las acciones de la barra de herramientas son reales (descargar, restablecer); no añadir botones decorativos.
4. Estados vacíos con ícono, título, qué hacer y un botón que lo resuelva.
5. Los hallazgos bajo cada gráfico son una lista con marcador: círculo verde (positivo),
   rombo ámbar (alerta), círculo gris (neutro). Las cifras se calculan en
   `src/application/services/insights_service.py`, nunca a mano.
6. Si un texto menciona un color de gráfico ("la barra amarilla"), debe coincidir con la paleta.
7. Streamlit cambia su DOM entre versiones: al estilizar un widget, inspeccionar su
   estructura real (p. ej. pestañas y radios usan react-aria desde 1.50).

## Antes de dar por terminado un cambio visual

- Abrir el dashboard (skill `run-dashboard`), recorrer las cinco vistas y tomar capturas.
- Probar: cambiar filtros, saltar a Modelos/Galería y volver (los filtros deben seguir igual),
  vaciar Departamentos (estado vacío) y "Restablecer filtros".
- `pytest -q` debe seguir pasando.
