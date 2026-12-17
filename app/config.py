"""Configuración leída del archivo .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")


def _bool(nombre, defecto=False):
    return os.getenv(nombre, str(defecto)).strip().lower() in ("1", "true", "si", "sí", "yes")


class Config:
    # IA local (Ollama)
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
    OLLAMA_MODELO = os.getenv("OLLAMA_MODELO", "qwen2.5:14b")

    # Telegram
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

    # Base de datos: sqlite (sin instalar nada) o mysql
    DB_TIPO = os.getenv("DB_TIPO", "sqlite").lower()
    DB_SQLITE = os.getenv("DB_SQLITE", str(RAIZ / "buscachamba.db"))
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PUERTO = int(os.getenv("DB_PUERTO", "3306"))
    DB_USUARIO = os.getenv("DB_USUARIO", "buscachamba")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NOMBRE = os.getenv("DB_NOMBRE", "buscachamba")

    # Búsqueda
    FUENTES = [f.strip() for f in os.getenv(
        "FUENTES", "workana,freelancer,getonbrd,remoteok,weworkremotely").split(",") if f.strip()]
    PALABRAS_BUSQUEDA = [p.strip() for p in os.getenv(
        "PALABRAS_BUSQUEDA",
        "python,arduino,esp32,mysql,chatbot,whatsapp,excel,automatizacion,inteligencia artificial,c++,java",
    ).split(",") if p.strip()]
    MINUTOS_ENTRE_BUSQUEDAS = int(os.getenv("MINUTOS_ENTRE_BUSQUEDAS", "30"))
    PUNTAJE_MINIMO = int(os.getenv("PUNTAJE_MINIMO", "6"))
    MAX_AVISOS_POR_RONDA = int(os.getenv("MAX_AVISOS_POR_RONDA", "8"))
    DIAS_MAXIMOS = int(os.getenv("DIAS_MAXIMOS", "7"))

    # Al aprobar desde Telegram: abrir el proyecto en la PC y copiar la propuesta
    ABRIR_EN_PC = _bool("ABRIR_EN_PC", True)

    PERFIL = RAIZ / "perfil.md"
    LOG = RAIZ / "buscachamba.log"


def leer_perfil() -> str:
    try:
        return Config.PERFIL.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
