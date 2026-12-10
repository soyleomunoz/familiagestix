# Familia Gestix – landing (index.html)

Sitio de una sola página (HTML/CSS/JS puro), publicado en GitHub Pages (soyleomunoz.github.io/familiagestix).
Presenta a GestixPro, GestixGo y GestixHome y a Leonardo Muñoz como fundador. Responder en español; cambios puntuales.

## Regla fija: "Proyectos y clientes" se sincroniza solo

Los bloques entre `<!-- AUTO:pro|go|home · inicio -->` y `<!-- AUTO:... · fin -->` de `index.html` (y `AUTO:llms` en `llms.txt`)
los genera `tools/sync_proyectos.py`. **No se editan a mano**: se cambia la fuente y el workflow
`.github/workflows/sync-proyectos.yml` (cada hora, o a mano desde Actions) actualiza esta web, sus imágenes en `img/proyectos/`,
`llms.txt` y la fecha del `sitemap.xml`.

Fuentes (lo publicado en cada web):
- **GestixPro** (gestixpro.cl): tarjetas `article.pf-card` de `#portfolio-grid` (sin `pf-familia`). Orden = `VITRINA_PROYECTOS`
  (más reciente primero) y después el resto; descripción corta de la vitrina si existe, si no el `<p>` de la tarjeta.
- **GestixGo**: bloque JSON `<script type="application/json" id="clientes-gestixgo">` (ver CLAUDE.md de soyleomunoz/gestixgo).
- **GestixHome**: arreglo `const PROPIEDADES = [...]` (titulo, estado, precio, datos, descripcion, fotos[0]).

Si alguna de esas estructuras cambia en su web, actualizar también `tools/sync_proyectos.py`. Si una fuente falla, su bloque queda
como estaba. Prueba local: `python3 tools/sync_proyectos.py --local DIR` (DIR con carpetas gestixpro, gestixgo y gestixhome).

## Otras reglas

- Nombres de las empresas: el final de GestixPro / GestixGo / GestixHome se alinea sobre una misma línea vertical en cada grupo
  de tarjetas (hero, fundador, contacto), usando columnas compartidas (subgrid) y el logo con `justify-self:end`.
- Esta web NO lleva la franja "Familia Gestix" del footer (sería redundante: toda la página presenta a la familia). La franja vive solo en gestixpro, gestixgo y gestixhome.
