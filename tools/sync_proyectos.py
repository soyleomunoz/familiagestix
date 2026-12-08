#!/usr/bin/env python3
"""Sincroniza la sección "Proyectos y clientes" de la web Familia Gestix.

Lee lo publicado en las webs de las tres empresas y regenera los bloques
marcados con <!-- AUTO:... · inicio --> / <!-- AUTO:... · fin --> en index.html
(y la lista de clientes de llms.txt). Descarga y achica las imágenes nuevas.

Fuentes:
  GestixPro  → tarjetas del portafolio (#portfolio-grid), sin las de "Familia Gestix";
               orden: el de VITRINA_PROYECTOS (más reciente primero) y luego el resto.
  GestixGo   → bloque JSON <script id="clientes-gestixgo">.
  GestixHome → arreglo PROPIEDADES del script.

Uso:
  python3 tools/sync_proyectos.py                  # lee las webs publicadas
  python3 tools/sync_proyectos.py --local DIR      # lee copias locales DIR/gestixpro, DIR/gestixgo, DIR/gestixhome

Si una fuente falla o no trae elementos, su bloque queda como estaba (nunca se vacía).
Necesita Pillow para las imágenes (pip install pillow).
"""
import argparse, datetime, html, io, json, os, re, sys, urllib.request, urllib.parse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FUENTES = {
    "pro":  "https://gestixpro.cl/",
    "go":   "https://soyleomunoz.github.io/gestixgo/",
    "home": "https://soyleomunoz.github.io/gestixhome/",
}
CARPETA_IMG = "img/proyectos"
ANCHO_IMG = 900
LOCAL = None
avisos = []

def leer(fuente, ruta=""):
    if LOCAL:
        nombre = {"pro": "gestixpro", "go": "gestixgo", "home": "gestixhome"}[fuente]
        with open(os.path.join(LOCAL, nombre, (ruta or "index.html").split("?")[0]), "rb") as f:
            return f.read()
    url = urllib.parse.urljoin(FUENTES[fuente], ruta)
    req = urllib.request.Request(url, headers={"User-Agent": "familiagestix-sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def texto(s):
    """HTML → texto plano (sin etiquetas, entidades resueltas, espacios normalizados)."""
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()

e = lambda s: html.escape(s or "", quote=True)

def guardar_imagen(fuente, ruta, slug):
    """Descarga la imagen, la deja en JPG de ANCHO_IMG px y devuelve (ruta, ancho, alto)."""
    destino = f"{CARPETA_IMG}/{slug}.jpg"
    try:
        from PIL import Image
        datos = leer(fuente, ruta)
        im = Image.open(io.BytesIO(datos)).convert("RGB")
        if im.width > ANCHO_IMG:
            im = im.resize((ANCHO_IMG, round(im.height * ANCHO_IMG / im.width)), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=80, optimize=True, progressive=True)
        abs_dest = os.path.join(RAIZ, destino)
        os.makedirs(os.path.dirname(abs_dest), exist_ok=True)
        viejo = open(abs_dest, "rb").read() if os.path.exists(abs_dest) else None
        if viejo != buf.getvalue():
            # Solo se reescribe si la imagen de origen cambió de verdad (evita commits por recompresión)
            if viejo is None or abs(len(viejo) - len(buf.getvalue())) > 200 or not _misma(viejo, im):
                open(abs_dest, "wb").write(buf.getvalue())
        w, h = Image.open(abs_dest).size
        return destino, w, h
    except Exception as ex:  # imagen no disponible: se usa la existente si la hay
        avisos.append(f"imagen {fuente}:{ruta} → {ex}")
        abs_dest = os.path.join(RAIZ, destino)
        if os.path.exists(abs_dest):
            try:
                from PIL import Image
                w, h = Image.open(abs_dest).size
            except Exception:
                w, h = 900, 563
            return destino, w, h
        return None, 0, 0

def _misma(viejo, im_nueva):
    from PIL import Image, ImageChops
    try:
        a = Image.open(io.BytesIO(viejo)).convert("RGB")
        if a.size != im_nueva.size:
            return False
        diff = ImageChops.difference(a.resize((64, 40)), im_nueva.resize((64, 40)))
        return max(max(px) for px in diff.getdata()) < 24
    except Exception:
        return False

ICO_EXT = '<svg aria-hidden="true"><use href="#i-ext"/></svg>'
ICO_ARR = '<svg aria-hidden="true"><use href="#i-arrow"/></svg>'

# ───────────────────────── GestixPro ─────────────────────────
def _clave(nombre):
    """Nombre normalizado para cruzar la vitrina con el portafolio ("KenpoChile" = "Kenpo Chile")."""
    return re.sub(r"[^a-z0-9]", "", nombre.lower().translate(str.maketrans("áéíóúñü", "aeiounu")))

def proyectos_pro():
    s = leer("pro").decode("utf-8")
    grid = s[s.index('id="portfolio-grid"'):]
    tarjetas = re.findall(r'<article class="pf-card([^"]*)"(.*?)</article>', grid, re.S)
    vit = {}
    m = re.search(r"VITRINA_PROYECTOS\s*=\s*\[(.*?)\];", s, re.S)
    if m:
        for i, o in enumerate(re.findall(r"\{(.*?)\}", m.group(1), re.S)):
            n = re.search(r"\bn:\s*'((?:[^'\\]|\\.)*)'", o); d = re.search(r"\bd:\s*'((?:[^'\\]|\\.)*)'", o)
            if n:
                vit[_clave(n.group(1).replace("\\'", "'"))] = (i, d.group(1).replace("\\'", "'") if d else "")
    items = []
    for k, (clases, cuerpo) in enumerate(tarjetas):
        if "pf-familia" in clases:
            continue
        h3 = re.search(r"<h3>(.*?)</h3>", cuerpo, re.S)
        img = re.search(r'<img[^>]*class="pf-thumb-img"[^>]*src="([^"]+)"', cuerpo) or re.search(r'<img[^>]*src="([^"]+)"', cuerpo)
        link = re.search(r'<a href="([^"]+)"[^>]*class="pf-link"[^>]*>(.*?)</a>', cuerpo, re.S)
        p = re.search(r"<p>(.*?)</p>", cuerpo, re.S)
        if not (h3 and img and link):
            continue
        nombre = texto(h3.group(1))
        orden, desc_corta = vit.get(_clave(nombre), (1000 + k, ""))
        slug = re.sub(r"^pf-", "", os.path.splitext(os.path.basename(img.group(1)))[0])
        items.append({
            "orden": orden, "nombre": nombre, "slug": slug, "img": img.group(1),
            "desc": desc_corta or (texto(p.group(1)) if p else ""),
            "url": html.unescape(link.group(1)),
            "dominio": texto(link.group(2)) or urllib.parse.urlparse(link.group(1)).netloc,
        })
    items.sort(key=lambda x: x["orden"])
    out = []
    for it in items:
        ruta, w, h = guardar_imagen("pro", it["img"], it["slug"])
        shot = f'<div class="shot"><img src="{ruta}" alt="Sitio web de {e(it["nombre"])}" width="{w}" height="{h}" loading="lazy"></div>' if ruta else ""
        out.append(f'        <a class="pcard" href="{e(it["url"])}" target="_blank" rel="noopener">{shot}<div class="pc-body"><h3>{e(it["nombre"])}</h3><p>{e(it["desc"])}</p><span class="dom">{e(it["dominio"])}{ICO_EXT}</span></div></a>')
    return out, [(it["nombre"], it["url"]) for it in items]

# ───────────────────────── GestixGo ─────────────────────────
def clientes_go():
    s = leer("go").decode("utf-8")
    m = re.search(r'<script type="application/json" id="clientes-gestixgo">(.*?)</script>', s, re.S)
    if not m:
        raise ValueError("no se encontró el bloque clientes-gestixgo")
    out = []
    for c in json.loads(m.group(1)):
        nombre = c.get("nombre", "").strip()
        if not nombre:
            continue
        slug = "go-" + re.sub(r"[^a-z0-9]+", "-", nombre.lower().translate(str.maketrans("áéíóúñü", "aeiounu"))).strip("-")
        shot = ""
        if c.get("imagen"):
            ruta, w, h = guardar_imagen("go", c["imagen"], slug)
            if ruta:
                shot = f'<div class="shot"><img src="{ruta}" alt="{e(c.get("alt") or nombre)}" width="{w}" height="{h}" loading="lazy"></div>'
        if c.get("url"):
            dom = urllib.parse.urlparse(c["url"]).netloc.replace("www.", "")
            cta = f'<a href="{e(c["url"])}" target="_blank" rel="noopener">Visitar {e(dom)}{ICO_EXT}</a>'
        else:
            cta = f'<a href="{FUENTES["go"]}" target="_blank" rel="noopener">Ver en GestixGo{ICO_EXT}</a>'
        out.append(
            f'        <article class="fcard">\n'
            f'          {shot}\n'
            f'          <div class="fc-body">\n'
            f'            <span class="tag">{e(c.get("etiqueta") or "Cliente")}</span>\n'
            f'            <h3>{e(nombre)}</h3>\n'
            f'            <p>{e(c.get("descripcion", ""))}</p>\n'
            f'            <div class="fc-cta">{cta}</div>\n'
            f'          </div>\n'
            f'        </article>')
    return out

# ───────────────────────── GestixHome ─────────────────────────
def _str(campo, obj):
    m = re.search(r"\b" + campo + r"\s*:\s*'((?:[^'\\]|\\.)*)'", obj) or re.search(r"\b" + campo + r'\s*:\s*"((?:[^"\\]|\\.)*)"', obj)
    return m.group(1).replace("\\'", "'").replace('\\"', '"') if m else ""

def _objetos(arr):
    """Separa los objetos de primer nivel de un arreglo JS (cuenta llaves, respeta comillas)."""
    res, nivel, ini, q, i = [], 0, None, None, 0
    while i < len(arr):
        ch = arr[i]
        if q:
            if ch == "\\": i += 1
            elif ch == q: q = None
        elif ch in "'\"`": q = ch
        elif ch == "{":
            if nivel == 0: ini = i
            nivel += 1
        elif ch == "}":
            nivel -= 1
            if nivel == 0: res.append(arr[ini:i + 1])
        i += 1
    return res

def propiedades_home():
    s = leer("home").decode("utf-8")
    m = re.search(r"const PROPIEDADES\s*=\s*\[", s)
    if not m:
        raise ValueError("no se encontró PROPIEDADES")
    i, nivel = m.end() - 1, 0
    for j in range(i, len(s)):
        if s[j] == "[": nivel += 1
        elif s[j] == "]":
            nivel -= 1
            if nivel == 0: break
    out = []
    for o in _objetos(s[i + 1:j]):
        titulo = _str("titulo", o)
        if not titulo:
            continue
        pid = _str("id", o) or re.sub(r"[^a-z0-9]+", "-", titulo.lower()).strip("-")
        estado, precio = _str("estado", o), _str("precio", o)
        datos = []
        md = re.search(r"\bdatos\s*:\s*\[(.*?)\]", o, re.S)
        if md:
            datos = [x.replace("\\'", "'") for x in re.findall(r"'((?:[^'\\]|\\.)*)'", md.group(1))][:4]
        foto = re.search(r"\bfotos\s*:\s*\[\s*\{(.*?)\}", o, re.S)
        shot = ""
        if foto:
            src, alt = _str("src", foto.group(1)), _str("alt", foto.group(1))
            if src:
                ruta, w, h = guardar_imagen("home", src, "home-" + pid)
                if ruta:
                    shot = f'<div class="shot"><img src="{ruta}" alt="{e(alt or titulo)}" width="{w}" height="{h}" loading="lazy"></div>'
        tag = " · ".join(x for x in [estado or "En venta", precio] if x)
        specs = f'\n            <ul class="specs">{"".join(f"<li>{e(d)}</li>" for d in datos)}</ul>' if datos else ""
        out.append(
            f'        <article class="fcard">\n'
            f'          {shot}\n'
            f'          <div class="fc-body">\n'
            f'            <span class="tag">{e(tag)}</span>\n'
            f'            <h3>{e(titulo)}</h3>\n'
            f'            <p>{e(_str("descripcion", o))}</p>{specs}\n'
            f'            <div class="fc-cta"><a href="{FUENTES["home"]}#propiedades" target="_blank" rel="noopener">Ver la propiedad en GestixHome{ICO_EXT}</a></div>\n'
            f'          </div>\n'
            f'        </article>')
    return out

# ───────────────────────── Escritura ─────────────────────────
def reemplazar(doc, clave, lineas):
    ini = re.search(r"[ \t]*<!-- AUTO:" + clave + r" · inicio[^>]*-->\n", doc)
    fin = re.search(r"[ \t]*<!-- AUTO:" + clave + r" · fin -->", doc)
    if not (ini and fin):
        raise ValueError(f"faltan los marcadores AUTO:{clave}")
    return doc[:ini.end()] + "\n".join(l.replace("\n          \n", "\n") for l in lineas) + "\n" + doc[fin.start():]

def main():
    global LOCAL
    ap = argparse.ArgumentParser()
    ap.add_argument("--local")
    LOCAL = ap.parse_args().local
    ruta_index = os.path.join(RAIZ, "index.html")
    doc = original = open(ruta_index, encoding="utf-8").read()
    clientes_pro = None
    for clave, fn in (("pro", proyectos_pro), ("go", clientes_go), ("home", propiedades_home)):
        try:
            res = fn()
            lineas = res[0] if clave == "pro" else res
            if clave == "pro":
                clientes_pro = res[1]
            if not lineas:
                avisos.append(f"{clave}: sin elementos, se deja como estaba"); continue
            doc = reemplazar(doc, clave, lineas)
            print(f"{clave}: {len(lineas)} elemento(s)")
        except Exception as ex:
            avisos.append(f"{clave}: {ex} (se deja como estaba)")
    cambio = doc != original
    if cambio:
        open(ruta_index, "w", encoding="utf-8").write(doc)
    if clientes_pro:
        ruta_llms = os.path.join(RAIZ, "llms.txt")
        l = open(ruta_llms, encoding="utf-8").read()
        nuevo = reemplazar(l, "llms", [f"- {n}: {u}" for n, u in clientes_pro])
        if nuevo != l:
            open(ruta_llms, "w", encoding="utf-8").write(nuevo); cambio = True
    if cambio:
        hoy = datetime.date.today().isoformat()
        ruta_sm = os.path.join(RAIZ, "sitemap.xml")
        sm = open(ruta_sm, encoding="utf-8").read()
        open(ruta_sm, "w", encoding="utf-8").write(re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{hoy}</lastmod>", sm, count=1))
    for a in avisos:
        print("AVISO:", a, file=sys.stderr)
    print("Cambios:", "sí" if cambio else "no")

if __name__ == "__main__":
    main()
