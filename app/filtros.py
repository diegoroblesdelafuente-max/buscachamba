"""Filtros rápidos antes de gastar tiempo de la IA: estafas, temas que Diego no acepta
y proyectos que no tienen nada que ver con sus habilidades."""
import re
import unicodedata


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", texto.lower())


# Señales de estafa: si aparece alguna, se descarta sin preguntar a la IA.
ESTAFA = [
    r"paga(r)? (para|por) (aplicar|postular|participar)",
    r"(costo|cuota|pago) de (inscripcion|registro|capacitacion|material)",
    r"compra(r)? (un|el|tu) kit",
    r"contacta(me|nos)? (por|en|via) telegram",
    r"(escribe|agrega)(me|nos)? (al|a mi|por) (whatsapp|telegram)",
    r"t\.me/",
    r"pago por adelantado",
    r"te (envio|enviamos) un cheque",
    r"(gana|ganar) \$?\d[\d,.]* (diarios|al dia|por dia) desde casa",
    r"(dar|poner) likes",
    r"resenas? (falsas|positivas pagadas)",
    r"reenvio de paquetes",
    r"recibir (dinero|transferencias) (en|a) tu cuenta",
    r"(datos|cuenta) bancari[oa]s? para (empezar|iniciar|aplicar)",
]

# Temas que Diego no acepta (ver perfil.md).
NO_ACEPTA = [
    r"casino", r"apuesta", r"betting", r"senales de trading", r"trading signals",
    r"(hacer|resolver|contestar) (mi )?(examen|tarea|tesis)",
    r"(scrap\w*|extraer|extraccion).{0,30}(datos|perfiles|correos|telefonos|leads).{0,40}(linkedin|facebook|instagram)",
    r"(linkedin|facebook|instagram).{0,40}scrap",
    r"cuentas falsas", r"bots? de seguidores", r"spam masivo", r"envio masivo",
    r"(para|dirigid[oa] a) (adolescentes|menores|ninos).{0,60}(emocional|terapia|compan)",
    r"adult[oa]s?\b.{0,20}contenido", r"onlyfans",
]

# Al menos una de estas debe aparecer para que valga la pena evaluarlo.
HABILIDADES = [
    "python", "arduino", "esp32", "esp8266", "raspberry", "mysql", "sql", "base de datos", "database",
    "chatbot", "bot", "whatsapp", "telegram", "excel", "vba", "macro", "automatiza", "automation",
    "inteligencia artificial", "machine learning", "ia ", " ai ", "llm", "gpt", "openai", "voz",
    "c++", "java", "html", "css", "flask", "api", "iot", "sensor", "electronica", "embebido",
    "fpga", "scraping web", "dashboard", "datos", "data", "script", "escritorio", "qt",
]


def coincide(patrones, texto) -> str | None:
    for p in patrones:
        if re.search(p, texto):
            return p
    return None


def prefiltrar(op: dict) -> tuple[bool, str]:
    """Devuelve (pasa, motivo). Si no pasa, el motivo explica por qué."""
    texto = normalizar(f" {op.get('titulo', '')} {op.get('descripcion', '')} ")
    if (p := coincide(ESTAFA, texto)):
        return False, f"posible estafa ({p})"
    if (p := coincide(NO_ACEPTA, texto)):
        return False, f"tema que no aceptas ({p})"
    if not any(h in texto for h in HABILIDADES):
        return False, "no usa tus habilidades"
    return True, "ok"
