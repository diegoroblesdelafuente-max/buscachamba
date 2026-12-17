"""BuscaChamba — busca trabajo por ti 24/7 con IA local y te avisa por Telegram.

Uso:
  python main.py probar             revisa que Ollama, Telegram y la base de datos funcionen
  python main.py correr             deja la app trabajando (búsquedas + bot de Telegram)
  python main.py buscar             hace una sola ronda e imprime/avisa lo encontrado
  python main.py responder "texto"  redacta respuestas para un mensaje de cliente
  python main.py chat-id            te dice tu TELEGRAM_CHAT_ID (escríbele algo al bot antes)
"""
import argparse
import logging
import signal
import sys
import threading

from app.config import Config, leer_perfil


def configurar_logs():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(Config.LOG, encoding="utf-8"), logging.StreamHandler(sys.stdout)],
    )


def armar(con_telegram=True):
    from app.db import BaseDatos
    from app.ia import IALocal
    from app.motor import Motor
    from app.telegram_bot import Telegram

    perfil = leer_perfil()
    if not perfil:
        sys.exit("Falta perfil.md junto a main.py")
    bd = BaseDatos(Config)
    ia = IALocal(Config, perfil)
    tg = Telegram(Config.TELEGRAM_TOKEN, Config.TELEGRAM_CHAT_ID) if con_telegram else None
    return Motor(Config, bd, ia, tg), tg


def cmd_probar(_):
    from app.db import BaseDatos
    from app.ia import IALocal
    from app.telegram_bot import Telegram

    todo_bien = True
    try:
        BaseDatos(Config)
        print(f"✅ Base de datos ({Config.DB_TIPO}) lista")
    except Exception as e:
        todo_bien = False
        print(f"❌ Base de datos: {e}")

    ok, msg = IALocal(Config, leer_perfil()).disponible()
    print(("✅ " if ok else "❌ ") + msg)
    todo_bien &= ok

    try:
        Telegram(Config.TELEGRAM_TOKEN, Config.TELEGRAM_CHAT_ID).enviar("👋 BuscaChamba conectado. Escribe /ayuda")
        print("✅ Telegram: te mandé un mensaje de prueba")
    except Exception as e:
        todo_bien = False
        print(f"❌ Telegram: {e}")

    print("\nTodo listo, corre: python main.py correr" if todo_bien else "\nArregla lo de arriba y vuelve a probar.")


def cmd_chat_id(_):
    import requests
    if not Config.TELEGRAM_TOKEN:
        sys.exit("Primero pon TELEGRAM_TOKEN en el .env")
    r = requests.get(f"https://api.telegram.org/bot{Config.TELEGRAM_TOKEN}/getUpdates", timeout=30).json()
    chats = {(u.get("message") or {}).get("chat", {}).get("id") for u in r.get("result", [])} - {None}
    if not chats:
        print("No veo mensajes. Mándale cualquier cosa a tu bot en Telegram y vuelve a correr esto.")
    for c in chats:
        print(f"TELEGRAM_CHAT_ID={c}")


def cmd_buscar(_):
    configurar_logs()
    motor, _tg = armar(con_telegram=bool(Config.TELEGRAM_TOKEN and Config.TELEGRAM_CHAT_ID))
    print(motor.ronda())


def cmd_responder(args):
    from app.ia import IALocal
    print(IALocal(Config, leer_perfil()).redactar_respuesta(args.texto))


def cmd_correr(_):
    from app.telegram_bot import escuchar

    configurar_logs()
    log = logging.getLogger("main")
    motor, tg = armar(con_telegram=True)
    detener = threading.Event()

    def salir(*_):
        log.info("Deteniendo…")
        detener.set()
        motor.despertar.set()

    signal.signal(signal.SIGINT, salir)
    signal.signal(signal.SIGTERM, salir)

    hilo_tg = threading.Thread(target=escuchar, args=(tg, motor.manejar, detener), daemon=True)
    hilo_tg.start()
    tg.enviar(f"🟢 BuscaChamba trabajando. Busco cada {Config.MINUTOS_ENTRE_BUSQUEDAS} min. /ayuda")
    log.info("Trabajando. Ctrl+C para detener.")
    motor.bucle(detener)


def main():
    p = argparse.ArgumentParser(description="BuscaChamba")
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("probar").set_defaults(f=cmd_probar)
    sub.add_parser("correr").set_defaults(f=cmd_correr)
    sub.add_parser("buscar").set_defaults(f=cmd_buscar)
    sub.add_parser("chat-id").set_defaults(f=cmd_chat_id)
    r = sub.add_parser("responder")
    r.add_argument("texto")
    r.set_defaults(f=cmd_responder)
    args = p.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
