"""El corazón de la app: busca, filtra, califica, redacta y te avisa.
Lo único que NO hace es enviar propuestas: eso lo decides y lo haces tú."""
import logging
import threading
import webbrowser

from . import filtros
from .fuentes import buscar_todas
from .ia import ErrorIA

log = logging.getLogger("motor")

AYUDA = """BuscaChamba 🤖
Busco proyectos y trabajo por ti, los califico y te dejo la propuesta escrita.
Tú decides con los botones:
✅ Usar → te mando la propuesta sola para copiar (y en tu PC se abre el proyecto con la propuesta copiada)
🔁 Otra versión · 💸 Más barata · ❌ Descartar

Comandos:
/buscar — buscar ahorita
/pendientes — ver las que no has decidido
/estado — números generales
/ayuda — este mensaje

¿Te escribió un cliente? Pégame su mensaje aquí (o reenvíamelo) y te propongo 2 respuestas."""


def _copiar_al_portapapeles(texto: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(texto)
        return True
    except Exception:
        return False


class Motor:
    def __init__(self, cfg, bd, ia, tg=None, buscador=buscar_todas):
        self.cfg, self.bd, self.ia, self.tg = cfg, bd, ia, tg
        self.buscador = buscador
        self.despertar = threading.Event()
        self._ronda_lock = threading.Lock()

    # ---------------------------------------------------------------- avisos
    def _avisar(self, texto, botones=None):
        if self.tg:
            try:
                return self.tg.enviar(texto, botones)
            except Exception as e:
                log.warning("No pude avisar por Telegram: %s", e)
        else:
            print(texto, "\n")
        return None

    def _tarjeta(self, op: dict) -> tuple[str, list]:
        prop = op.get("num_propuestas")
        pub = op.get("publicado")
        texto = (
            f"🔥 {op['puntaje']}/10 · {op['fuente'].upper()}\n"
            f"{op['titulo']}\n"
            f"💰 {op.get('presupuesto') or 'sin presupuesto'}"
            f"{f' · 📨 {prop} propuestas' if prop is not None else ''}"
            f"{f' · 🕒 {pub}' if pub else ''}\n"
            f"🔗 {op['url']}\n\n"
            f"Por qué: {op.get('motivo') or '-'}\n\n"
            f"✍️ Propuesta ({op.get('precio_sugerido') or '?'} · {op.get('plazo') or '?'}):\n\n"
            f"{op.get('propuesta') or ''}"
        )
        i = op["id"]
        botones = [
            [{"text": "✅ Usar", "callback_data": f"ap:{i}"},
             {"text": "❌ Descartar", "callback_data": f"no:{i}"}],
            [{"text": "🔁 Otra versión", "callback_data": f"re:{i}"},
             {"text": "💸 Más barata", "callback_data": f"ba:{i}"}],
        ]
        return texto, botones

    # ----------------------------------------------------------------- ronda
    def procesar(self, op: dict) -> dict | None:
        """Guarda, filtra y (si vale la pena) califica y redacta. Devuelve la fila si quedó pendiente."""
        if self.bd.existe(op["fuente"], op["id_externo"]):
            return None
        id_op = self.bd.guardar(op)

        pasa, motivo = filtros.prefiltrar(op)
        if not pasa:
            self.bd.actualizar(id_op, estado="descartada", motivo=motivo, puntaje=0)
            return None

        evaluacion = self.ia.evaluar(op)
        motivo = evaluacion["motivo"]
        if evaluacion["riesgo"] and evaluacion["riesgo"].lower() not in ("ninguno", "ninguna", "none", ""):
            motivo += f" · ⚠️ {evaluacion['riesgo']}"
        if evaluacion["puntaje"] < self.cfg.PUNTAJE_MINIMO:
            self.bd.actualizar(id_op, estado="descartada", puntaje=evaluacion["puntaje"], motivo=motivo)
            return None

        borrador = self.ia.redactar_propuesta(op)
        self.bd.actualizar(id_op, estado="pendiente", puntaje=evaluacion["puntaje"], motivo=motivo,
                           propuesta=borrador["propuesta"], precio_sugerido=borrador["precio_sugerido"],
                           plazo=borrador["plazo"])
        return self.bd.obtener(id_op)

    def ronda(self) -> dict:
        if not self._ronda_lock.acquire(blocking=False):
            return {"omitida": True}
        try:
            encontradas, errores = self.buscador(self.cfg)
            nuevas = [o for o in encontradas if not self.bd.existe(o["fuente"], o["id_externo"])]
            listas = []
            for op in nuevas:
                try:
                    fila = self.procesar(op)
                except ErrorIA as e:
                    log.error("IA: %s", e)
                    self._avisar(f"⚠️ La IA local no respondió: {e}\nReviso de nuevo en la siguiente ronda.")
                    break
                except Exception:
                    log.exception("Error procesando %s", op.get("url"))
                    continue
                if fila:
                    listas.append(fila)

            listas.sort(key=lambda f: f["puntaje"] or 0, reverse=True)
            for fila in listas[: self.cfg.MAX_AVISOS_POR_RONDA]:
                self._avisar(*self._tarjeta(fila))
            if len(listas) > self.cfg.MAX_AVISOS_POR_RONDA:
                self._avisar(f"Hay {len(listas) - self.cfg.MAX_AVISOS_POR_RONDA} más guardadas. Usa /pendientes.")

            resultado = {"encontradas": len(encontradas), "nuevas": len(nuevas),
                         "avisadas": min(len(listas), self.cfg.MAX_AVISOS_POR_RONDA), "errores": errores}
            log.info("Ronda: %s", resultado)
            return resultado
        finally:
            self._ronda_lock.release()

    def bucle(self, detener: threading.Event):
        while not detener.is_set():
            try:
                self.ronda()
            except Exception:
                log.exception("Falló la ronda")
            self.despertar.wait(self.cfg.MINUTOS_ENTRE_BUSQUEDAS * 60)
            self.despertar.clear()

    # ------------------------------------------------------- tus decisiones
    def manejar(self, update: dict):
        if "callback_query" in update:
            return self._boton(update["callback_query"])
        mensaje = update.get("message", {})
        texto = (mensaje.get("text") or mensaje.get("caption") or "").strip()
        if not texto:
            return
        comando = texto.split()[0].lower().split("@")[0]
        if comando in ("/start", "/ayuda", "/help"):
            self._avisar(AYUDA)
        elif comando == "/estado":
            r = self.bd.resumen()
            self._avisar("📊 " + " · ".join(f"{k}: {v}" for k, v in sorted(r.items())) if r else "Aún no hay nada.")
        elif comando == "/pendientes":
            filas = self.bd.pendientes(5)
            if not filas:
                self._avisar("No tienes pendientes 🙌")
            for f in filas:
                self._avisar(*self._tarjeta(f))
        elif comando == "/buscar":
            self._avisar("Va, busco ahorita 🔎")
            self.despertar.set()
        elif texto.startswith("/"):
            self._avisar("No conozco ese comando. /ayuda")
        else:
            self._responder_cliente(texto)

    def _responder_cliente(self, texto: str):
        self._avisar("Dame un momento, te armo la respuesta ✍️")
        try:
            borrador = self.ia.redactar_respuesta(texto)
        except ErrorIA as e:
            self._avisar(f"⚠️ No pude: {e}")
            return
        for parte in [p.strip() for p in borrador.split("---") if p.strip()]:
            self._avisar(parte)
        self._avisar("☝️ Cópiala, ajusta lo que esté entre [corchetes] y mándala tú.")

    def _boton(self, cb: dict):
        accion, _, id_txt = (cb.get("data") or "").partition(":")
        id_msg = cb.get("message", {}).get("message_id")
        try:
            op = self.bd.obtener(int(id_txt))
        except ValueError:
            op = None
        if not op:
            self.tg and self.tg.contestar_boton(cb["id"], "Ya no existe")
            return

        if accion == "ap":
            self.bd.actualizar(op["id"], estado="aprobada")
            self.tg and self.tg.contestar_boton(cb["id"], "Listo, cópiala y mándala")
            self.tg and id_msg and self.tg.quitar_botones(id_msg)
            self._avisar(op["propuesta"])
            extra = ""
            if self.cfg.ABRIR_EN_PC:
                copiada = _copiar_al_portapapeles(op["propuesta"])
                webbrowser.open(op["url"])
                extra = " En tu PC ya se abrió el proyecto" + (" y la propuesta está copiada (Ctrl+V)." if copiada else ".")
            self._avisar(f"☝️ Propuesta para: {op['titulo']}\n💰 {op.get('precio_sugerido')} · ⏱ {op.get('plazo')}\n🔗 {op['url']}\n{extra}")

        elif accion == "no":
            self.bd.actualizar(op["id"], estado="ignorada")
            self.tg and self.tg.contestar_boton(cb["id"], "Descartada")
            self.tg and id_msg and self.tg.quitar_botones(id_msg)

        elif accion in ("re", "ba"):
            self.tg and self.tg.contestar_boton(cb["id"], "Escribiendo otra versión…")
            indicacion = ("Haz una versión distinta a la anterior, con otro enfoque."
                          if accion == "re" else
                          "Baja el precio un poco más (sin que se vea sospechoso) y menciónalo como precio de lanzamiento.")
            try:
                nuevo = self.ia.redactar_propuesta(op, indicacion=indicacion)
            except ErrorIA as e:
                self._avisar(f"⚠️ No pude: {e}")
                return
            self.bd.actualizar(op["id"], propuesta=nuevo["propuesta"],
                               precio_sugerido=nuevo["precio_sugerido"], plazo=nuevo["plazo"])
            self.tg and id_msg and self.tg.quitar_botones(id_msg)
            self._avisar(*self._tarjeta(self.bd.obtener(op["id"])))
