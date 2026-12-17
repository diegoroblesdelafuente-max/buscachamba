"""Fuentes de oportunidades. Cada fuente lee páginas o APIs PÚBLICAS, pocas veces por hora,
sin iniciar sesión. Si una falla, se registra y las demás siguen.

Cada función devuelve una lista de dicts con:
  fuente, id_externo, titulo, url, descripcion, presupuesto, publicado, num_propuestas
"""
import html
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

log = logging.getLogger("fuentes")

CABECERAS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/124.0 Safari/537.36 BuscaChamba/1.0 (uso personal)",
    "Accept-Language": "es-MX,es;q=0.9,en;q=0.8",
}
PAUSA = 2  # segundos entre peticiones al mismo sitio


def _get(url, **kw):
    r = requests.get(url, headers=CABECERAS, timeout=30, **kw)
    r.raise_for_status()
    return r


def _limpiar(texto) -> str:
    texto = html.unescape(texto or "")
    texto = BeautifulSoup(texto, "html.parser").get_text(" ") if "<" in texto else texto
    return re.sub(r"\s+", " ", texto).strip()


def _num(texto):
    m = re.search(r"\d+", str(texto or ""))
    return int(m.group(0)) if m else None


# ---------------------------------------------------------------- Workana ---
WORKANA_URLS = [
    "https://www.workana.com/jobs?category=it-programming&language=es",
    "https://www.workana.com/jobs?category=it-programming&subcategory=artificial-intelligence",
    "https://www.workana.com/jobs?category=engineering-manufacturing",
]


def _workana_desde_html(texto: str) -> list[dict]:
    sopa = BeautifulSoup(texto, "html.parser")
    resultados = []
    for item in sopa.select(".project-item"):
        enlace = item.select_one("h2 a, .project-title a, a[href*='/job/']")
        if not enlace or "/job/" not in (enlace.get("href") or ""):
            continue
        href = enlace["href"]
        url = href if href.startswith("http") else "https://www.workana.com" + href.split("?")[0]
        slug = url.rstrip("/").split("/job/")[-1]
        texto_item = item.get_text(" ", strip=True)
        presupuesto = item.select_one(".budget, .values, [class*='budget']")
        m_prop = re.search(r"Propuestas:\s*(\d+)", texto_item)
        m_pub = re.search(r"Publicado:\s*([^P]+?)(?:Propuestas|$)", texto_item)
        desc = item.select_one(".html-desc, .project-details, p")
        resultados.append({
            "fuente": "workana", "id_externo": slug,
            "titulo": _limpiar(enlace.get("title") or enlace.get_text()),
            "url": url,
            "descripcion": _limpiar(desc.get_text(" ") if desc else texto_item),
            "presupuesto": _limpiar(presupuesto.get_text(" ")) if presupuesto else "",
            "publicado": m_pub.group(1).strip() if m_pub else "",
            "num_propuestas": int(m_prop.group(1)) if m_prop else None,
        })
    return resultados


def _workana_desde_json(texto: str) -> list[dict]:
    """Workana a veces trae los resultados como JSON dentro de un atributo del HTML."""
    resultados = []
    for crudo in re.findall(r":results-initials=\"(.*?)\"", texto, re.S):
        try:
            datos = json.loads(html.unescape(crudo))
        except json.JSONDecodeError:
            continue
        for p in datos.get("results", []):
            slug = p.get("slug") or ""
            if not slug:
                continue
            resultados.append({
                "fuente": "workana", "id_externo": slug,
                "titulo": _limpiar(p.get("title")),
                "url": f"https://www.workana.com/job/{slug}",
                "descripcion": _limpiar(p.get("description")),
                "presupuesto": _limpiar(p.get("budget")),
                "publicado": _limpiar(p.get("postedDate") or p.get("publishedDate")),
                "num_propuestas": _num(p.get("bidsCount") or p.get("totalBids")),
            })
    return resultados


def workana(cfg) -> list[dict]:
    vistos, salida = set(), []
    for url in WORKANA_URLS:
        texto = _get(url).text
        for op in _workana_desde_json(texto) or _workana_desde_html(texto):
            if op["id_externo"] not in vistos:
                vistos.add(op["id_externo"])
                salida.append(op)
        time.sleep(PAUSA)
    return salida


# ------------------------------------------------------------- Freelancer ---
def freelancer(cfg) -> list[dict]:
    """API pública de Freelancer.com (no requiere sesión para listar proyectos activos)."""
    salida, vistos = [], set()
    limite_ts = time.time() - cfg.DIAS_MAXIMOS * 86400
    for palabra in cfg.PALABRAS_BUSQUEDA[:6]:
        r = _get("https://www.freelancer.com/api/projects/0.1/projects/active/",
                 params={"query": palabra, "limit": 20, "full_description": "true",
                         "job_details": "true", "sort_field": "time_updated"})
        for p in r.json().get("result", {}).get("projects", []):
            pid = p.get("id")
            if pid in vistos or (p.get("time_submitted") or 0) < limite_ts:
                continue
            vistos.add(pid)
            presupuesto = p.get("budget") or {}
            moneda = (p.get("currency") or {}).get("code", "")
            salida.append({
                "fuente": "freelancer", "id_externo": str(pid),
                "titulo": _limpiar(p.get("title")),
                "url": f"https://www.freelancer.com/projects/{p.get('seo_url', pid)}",
                "descripcion": _limpiar(p.get("description") or p.get("preview_description")),
                "presupuesto": f"{presupuesto.get('minimum', '?')}-{presupuesto.get('maximum', '?')} {moneda}".strip(),
                "publicado": datetime.fromtimestamp(p.get("time_submitted", 0), timezone.utc).strftime("%Y-%m-%d"),
                "num_propuestas": (p.get("bid_stats") or {}).get("bid_count"),
            })
        time.sleep(PAUSA)
    return salida


# -------------------------------------------------------------- Get on Board ---
def getonbrd(cfg) -> list[dict]:
    """Empleos de tecnología en Latinoamérica (API pública)."""
    salida, vistos = [], set()
    for palabra in ("python", "datos", "inteligencia artificial", "practicante", "junior"):
        r = _get("https://www.getonbrd.com/api/v0/search/jobs",
                 params={"query": palabra, "per_page": 20, "expand": '["company"]'})
        for j in r.json().get("data", []):
            jid = j.get("id")
            if jid in vistos:
                continue
            vistos.add(jid)
            a = j.get("attributes", {})
            empresa = ((a.get("company") or {}).get("data") or {}).get("attributes", {}).get("name", "")
            sueldo = ""
            if a.get("min_salary") or a.get("max_salary"):
                sueldo = f"{a.get('min_salary') or '?'}-{a.get('max_salary') or '?'} USD/mes"
            publicado = a.get("published_at")
            salida.append({
                "fuente": "getonbrd", "id_externo": str(jid),
                "titulo": _limpiar(f"{a.get('title', '')} — {empresa}".strip(" —")),
                "url": (j.get("links") or {}).get("public_url") or f"https://www.getonbrd.com/jobs/{jid}",
                "descripcion": _limpiar(f"{a.get('description', '')} {a.get('functions', '')}"),
                "presupuesto": sueldo,
                "publicado": datetime.fromtimestamp(publicado, timezone.utc).strftime("%Y-%m-%d")
                if isinstance(publicado, (int, float)) else str(publicado or ""),
                "num_propuestas": None,
            })
        time.sleep(PAUSA)
    return salida


# ---------------------------------------------------------------- Remote OK ---
def remoteok(cfg) -> list[dict]:
    datos = _get("https://remoteok.com/api").json()
    interes = {"python", "junior", "ai", "machine learning", "data", "sql", "automation", "iot", "embedded"}
    salida = []
    for j in datos[1:] if datos and isinstance(datos[0], dict) and "legal" in datos[0] else datos:
        etiquetas = {t.lower() for t in j.get("tags", [])}
        if not etiquetas & interes:
            continue
        sueldo = ""
        if j.get("salary_min"):
            sueldo = f"{j.get('salary_min')}-{j.get('salary_max') or '?'} USD/año"
        salida.append({
            "fuente": "remoteok", "id_externo": str(j.get("id")),
            "titulo": _limpiar(f"{j.get('position', '')} — {j.get('company', '')}"),
            "url": j.get("url") or f"https://remoteok.com/remote-jobs/{j.get('id')}",
            "descripcion": _limpiar(j.get("description")),
            "presupuesto": sueldo,
            "publicado": (j.get("date") or "")[:10],
            "num_propuestas": None,
        })
    return salida


# ---------------------------------------------------------- We Work Remotely ---
def weworkremotely(cfg) -> list[dict]:
    raiz = ET.fromstring(_get("https://weworkremotely.com/categories/remote-programming-jobs.rss").content)
    salida = []
    for item in raiz.iter("item"):
        enlace = (item.findtext("link") or "").strip()
        salida.append({
            "fuente": "weworkremotely", "id_externo": enlace.rstrip("/").split("/")[-1] or enlace,
            "titulo": _limpiar(item.findtext("title")),
            "url": enlace,
            "descripcion": _limpiar(item.findtext("description")),
            "presupuesto": "",
            "publicado": (item.findtext("pubDate") or "")[:16],
            "num_propuestas": None,
        })
    return salida


FUENTES = {
    "workana": workana,
    "freelancer": freelancer,
    "getonbrd": getonbrd,
    "remoteok": remoteok,
    "weworkremotely": weworkremotely,
}


def buscar_todas(cfg) -> tuple[list[dict], dict]:
    """Corre las fuentes activas. Devuelve (oportunidades, errores_por_fuente)."""
    todas, errores = [], {}
    for nombre in cfg.FUENTES:
        funcion = FUENTES.get(nombre)
        if not funcion:
            errores[nombre] = "fuente desconocida"
            continue
        try:
            encontradas = funcion(cfg)
            log.info("%s: %d resultados", nombre, len(encontradas))
            todas.extend(o for o in encontradas if o.get("titulo") and o.get("url"))
        except Exception as e:  # una fuente rota no tumba a las demás
            log.warning("Falló la fuente %s: %s", nombre, e)
            errores[nombre] = str(e)[:200]
    return todas, errores
