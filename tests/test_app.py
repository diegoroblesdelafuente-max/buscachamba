import threading
import types

import pytest

from app import filtros
from app.db import BaseDatos
from app.fuentes import _workana_desde_html, _workana_desde_json
from app.ia import ErrorIA, extraer_json
from app.motor import Motor


def cfg(tmp_path):
    return types.SimpleNamespace(
        DB_TIPO="sqlite", DB_SQLITE=str(tmp_path / "t.db"), PUNTAJE_MINIMO=6,
        MAX_AVISOS_POR_RONDA=2, MINUTOS_ENTRE_BUSQUEDAS=30, ABRIR_EN_PC=False)


def op(i, titulo="Bot de WhatsApp con Python", desc="Necesito un chatbot de whatsapp en python"):
    return {"fuente": "prueba", "id_externo": str(i), "titulo": titulo, "url": f"https://x.com/{i}",
            "descripcion": desc, "presupuesto": "MX$1000", "publicado": "hoy", "num_propuestas": 3}


class IAFalsa:
    def __init__(self, puntaje=8):
        self.puntaje = puntaje
        self.llamadas = []

    def evaluar(self, o):
        self.llamadas.append(("evaluar", o["id_externo"]))
        return {"puntaje": self.puntaje, "motivo": "encaja", "riesgo": "ninguno"}

    def redactar_propuesta(self, o, indicacion=""):
        self.llamadas.append(("redactar", indicacion))
        return {"propuesta": f"Hola, propuesta {indicacion}".strip(), "precio_sugerido": "MX$300", "plazo": "5 días"}

    def redactar_respuesta(self, texto, contexto=""):
        return "Versión 1\n---\nVersión 2"


class TGFalso:
    def __init__(self):
        self.enviados, self.botones_quitados, self.respuestas_boton = [], [], []

    def enviar(self, texto, botones=None):
        self.enviados.append((texto, botones))
        return {"message_id": len(self.enviados)}

    def quitar_botones(self, i):
        self.botones_quitados.append(i)

    def contestar_boton(self, i, texto=""):
        self.respuestas_boton.append(texto)


# ------------------------------------------------------------------ filtros
@pytest.mark.parametrize("texto", [
    "Para aplicar debes pagar por aplicar 200 pesos",
    "Contactanos por Telegram para mas detalles t.me/algo",
    "Bot de señales de trading para casino online",
    "Necesito scraping de perfiles de LinkedIn con correos",
    "Hazme mi tesis de inteligencia artificial y hacer mi examen",
])
def test_prefiltro_descarta(texto):
    pasa, motivo = filtros.prefiltrar({"titulo": texto, "descripcion": "python"})
    assert not pasa and motivo != "ok"


def test_prefiltro_descarta_sin_habilidades():
    assert filtros.prefiltrar({"titulo": "Diseño de logo", "descripcion": "Ilustrador para logo"}) == (False, "no usa tus habilidades")


def test_prefiltro_acepta():
    assert filtros.prefiltrar(op(1))[0]


# ----------------------------------------------------------------------- ia
def test_extraer_json_con_texto_alrededor():
    assert extraer_json('Claro: {"puntaje": 7} listo') == {"puntaje": 7}
    with pytest.raises(ErrorIA):
        extraer_json("sin json")


# ------------------------------------------------------------------- fuentes
def test_workana_html():
    html = """<div class="project-item"><h2><a href="/job/bot-whatsapp?ref=x" title="Bot WhatsApp">Bot</a></h2>
    <span class="budget">MX$ 1.000</span> Publicado: Hace 1 hora Propuestas: 4 <p>Necesito un bot</p></div>"""
    r = _workana_desde_html(html)
    assert r[0]["id_externo"] == "bot-whatsapp"
    assert r[0]["num_propuestas"] == 4
    assert r[0]["url"] == "https://www.workana.com/job/bot-whatsapp"


def test_workana_json():
    html = '<search :results-initials="{&quot;results&quot;:[{&quot;slug&quot;:&quot;abc&quot;,&quot;title&quot;:&quot;Bot&quot;,&quot;bidsCount&quot;:&quot;3 propuestas&quot;}]}"></search>'
    r = _workana_desde_json(html)
    assert r[0]["id_externo"] == "abc" and r[0]["num_propuestas"] == 3


# --------------------------------------------------------------------- motor
def armar(tmp_path, puntaje=8, ops=None):
    c = cfg(tmp_path)
    bd = BaseDatos(c)
    ia, tg = IAFalsa(puntaje), TGFalso()
    ops = ops if ops is not None else [op(1), op(2), op(3), op(4, "Diseño de logo", "ilustracion")]
    m = Motor(c, bd, ia, tg, buscador=lambda _c: (ops, {}))
    return m, bd, ia, tg


def test_ronda_filtra_redacta_y_limita_avisos(tmp_path):
    m, bd, ia, tg = armar(tmp_path)
    r = m.ronda()
    assert r["nuevas"] == 4 and r["avisadas"] == 2
    assert bd.resumen() == {"pendiente": 3, "descartada": 1}
    # 2 tarjetas + aviso de "hay más"
    assert len(tg.enviados) == 3 and "más guardadas" in tg.enviados[-1][0]
    # la tarjeta trae botones y la propuesta
    assert "Hola, propuesta" in tg.enviados[0][0] and tg.enviados[0][1]


def test_ronda_no_repite(tmp_path):
    m, bd, ia, tg = armar(tmp_path)
    m.ronda()
    n = len(ia.llamadas)
    r = m.ronda()
    assert r["nuevas"] == 0 and len(ia.llamadas) == n


def test_puntaje_bajo_se_descarta(tmp_path):
    m, bd, ia, tg = armar(tmp_path, puntaje=3, ops=[op(1)])
    m.ronda()
    assert bd.resumen() == {"descartada": 1} and tg.enviados == []


def test_botones(tmp_path):
    m, bd, ia, tg = armar(tmp_path, ops=[op(1)])
    m.ronda()
    cb = lambda acc: {"callback_query": {"id": "c", "data": f"{acc}:1", "message": {"message_id": 9}}}

    m.manejar(cb("ba"))
    assert ("redactar", ) != ia.llamadas[-1] and "precio" in ia.llamadas[-1][1].lower()
    assert bd.obtener(1)["estado"] == "pendiente"

    m.manejar(cb("ap"))
    assert bd.obtener(1)["estado"] == "aprobada"
    assert any(t.startswith("Hola, propuesta") for t, _ in tg.enviados)  # propuesta sola para copiar

    m.manejar(cb("no"))
    assert bd.obtener(1)["estado"] == "ignorada"


def test_mensaje_de_cliente_y_comandos(tmp_path):
    m, bd, ia, tg = armar(tmp_path, ops=[])
    m.manejar({"message": {"text": "Hola, ¿cuánto cobras por el bot?", "chat": {"id": 1}}})
    textos = [t for t, _ in tg.enviados]
    assert "Versión 1" in textos and "Versión 2" in textos
    m.manejar({"message": {"text": "/buscar", "chat": {"id": 1}}})
    assert m.despertar.is_set()


def test_actualizar_rechaza_campos_raros(tmp_path):
    bd = BaseDatos(cfg(tmp_path))
    i = bd.guardar(op(1))
    with pytest.raises(ValueError):
        bd.actualizar(i, url="otra")
    with pytest.raises(ValueError):
        bd.actualizar(i, estado="enviada")


def test_telegram_ignora_otros_chats():
    from app.telegram_bot import Telegram
    tg = Telegram("t", "123")
    assert tg.es_mio({"message": {"chat": {"id": 123}}})
    assert not tg.es_mio({"message": {"chat": {"id": 999}}})
    assert not tg.es_mio({"callback_query": {"message": {"chat": {"id": 999}}}})
