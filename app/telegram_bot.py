"""Bot de Telegram: te avisa de cada oportunidad buena y recibe tus decisiones.
Solo obedece a TU chat (TELEGRAM_CHAT_ID); ignora a cualquier otra persona."""
import logging
import time

import requests

log = logging.getLogger("telegram")
LIMITE = 4000  # Telegram corta en 4096


def _cortar(texto: str, n=LIMITE) -> str:
    return texto if len(texto) <= n else texto[: n - 1] + "…"


class Telegram:
    def __init__(self, token: str, chat_id: str):
        if not token or not chat_id:
            raise ValueError("Falta TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en el .env")
        self.base = f"https://api.telegram.org/bot{token}"
        self.chat_id = str(chat_id)
        self._offset = None

    def _llamar(self, metodo: str, **datos):
        r = requests.post(f"{self.base}/{metodo}", json=datos, timeout=60)
        cuerpo = r.json()
        if not cuerpo.get("ok"):
            raise RuntimeError(f"Telegram {metodo}: {cuerpo.get('description')}")
        return cuerpo["result"]

    def enviar(self, texto: str, botones=None):
        datos = {"chat_id": self.chat_id, "text": _cortar(texto), "disable_web_page_preview": True}
        if botones:
            datos["reply_markup"] = {"inline_keyboard": botones}
        return self._llamar("sendMessage", **datos)

    def quitar_botones(self, id_mensaje: int):
        try:
            self._llamar("editMessageReplyMarkup", chat_id=self.chat_id, message_id=id_mensaje,
                         reply_markup={"inline_keyboard": []})
        except RuntimeError as e:
            log.debug("No pude quitar botones: %s", e)

    def contestar_boton(self, id_callback: str, texto: str = ""):
        try:
            self._llamar("answerCallbackQuery", callback_query_id=id_callback, text=texto[:190])
        except RuntimeError as e:
            log.debug("answerCallbackQuery: %s", e)

    def actualizaciones(self, espera=30):
        datos = {"timeout": espera, "allowed_updates": ["message", "callback_query"]}
        if self._offset is not None:
            datos["offset"] = self._offset
        r = requests.post(f"{self.base}/getUpdates", json=datos, timeout=espera + 15)
        cuerpo = r.json()
        if not cuerpo.get("ok"):
            raise RuntimeError(cuerpo.get("description"))
        for u in cuerpo["result"]:
            self._offset = u["update_id"] + 1
            yield u

    def es_mio(self, update: dict) -> bool:
        if "callback_query" in update:
            chat = update["callback_query"].get("message", {}).get("chat", {})
        else:
            chat = update.get("message", {}).get("chat", {})
        return str(chat.get("id")) == self.chat_id


def escuchar(tg: Telegram, manejador, detener):
    """Bucle de lectura. `manejador(update)` procesa cada actualización tuya."""
    while not detener.is_set():
        try:
            for u in tg.actualizaciones():
                if tg.es_mio(u):
                    try:
                        manejador(u)
                    except Exception:
                        log.exception("Error manejando una actualización")
                else:
                    log.warning("Ignoré un mensaje de un chat que no es el tuyo")
        except Exception as e:
            log.warning("Telegram no respondió (%s); reintento en 15 s", e)
            time.sleep(15)
