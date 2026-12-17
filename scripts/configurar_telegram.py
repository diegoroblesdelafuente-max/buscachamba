"""Configura Telegram: pide el token (sin mostrarlo), encuentra tu chat id y escribe el .env."""
import getpass
import re
import sys
import time
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
ENV = RAIZ / ".env"
EJEMPLO = RAIZ / ".env.example"


def poner(texto: str, clave: str, valor: str) -> str:
    linea = f"{clave}={valor}"
    if re.search(rf"^{clave}=.*$", texto, re.M):
        return re.sub(rf"^{clave}=.*$", lambda _m: linea, texto, flags=re.M)
    return texto.rstrip("\n") + "\n" + linea + "\n"


def main():
    print("\n1) En Telegram busca @BotFather, escribe /newbot y sigue los pasos.")
    print("2) Copia el token que te da, pégalo aquí (clic derecho o Ctrl+V) y presiona Enter.\n")
    token = input("Token del bot: ").strip().strip('"').strip("'")
    if not token:
        sys.exit("No pegaste nada. Vuelve a abrir configurar_telegram.bat")
    # Limpia la pantalla para que el token no se quede visible
    import os
    os.system("cls" if os.name == "nt" else "clear")
    r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=20).json()
    if not r.get("ok"):
        sys.exit("Ese token no funciona. Revisa que lo copiaste completo y vuelve a intentar.")
    usuario = r["result"]["username"]
    print(f"\nBot encontrado: @{usuario}")
    print(f"Ahora abre https://t.me/{usuario} en tu cel, pícale Iniciar y mándale 'hola'.")
    print("Te espero hasta 3 minutos...")

    chat_id = None
    fin = time.time() + 180
    while time.time() < fin and not chat_id:
        datos = requests.get(f"https://api.telegram.org/bot{token}/getUpdates",
                             params={"timeout": 20}, timeout=30).json()
        for u in datos.get("result", []):
            chat = (u.get("message") or {}).get("chat") or {}
            if chat.get("type") == "private":
                chat_id = chat["id"]
    if not chat_id:
        sys.exit("No me llegó tu mensaje. Corre configurar_telegram.bat otra vez.")

    texto = ENV.read_text(encoding="utf-8") if ENV.exists() else EJEMPLO.read_text(encoding="utf-8")
    texto = poner(texto, "TELEGRAM_TOKEN", token)
    texto = poner(texto, "TELEGRAM_CHAT_ID", str(chat_id))
    ENV.write_text(texto, encoding="utf-8")
    print(f"\nListo, guardé tu configuración en {ENV}")


if __name__ == "__main__":
    main()
