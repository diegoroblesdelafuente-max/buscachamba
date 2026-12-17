"""Base de datos de oportunidades. Funciona con SQLite (por defecto) o MySQL."""
import threading
from datetime import datetime

ESQUEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS oportunidad (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fuente          TEXT NOT NULL,
    id_externo      TEXT NOT NULL,
    titulo          TEXT NOT NULL,
    url             TEXT NOT NULL,
    descripcion     TEXT,
    presupuesto     TEXT,
    publicado       TEXT,
    num_propuestas  INTEGER,
    puntaje         INTEGER,
    motivo          TEXT,
    propuesta       TEXT,
    precio_sugerido TEXT,
    plazo           TEXT,
    estado          TEXT NOT NULL DEFAULT 'nueva',
    creado          TEXT NOT NULL,
    actualizado     TEXT NOT NULL,
    UNIQUE (fuente, id_externo)
)
"""

ESQUEMA_MYSQL = """
CREATE TABLE IF NOT EXISTS oportunidad (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    fuente          VARCHAR(40)  NOT NULL,
    id_externo      VARCHAR(255) NOT NULL,
    titulo          VARCHAR(500) NOT NULL,
    url             VARCHAR(1000) NOT NULL,
    descripcion     TEXT,
    presupuesto     VARCHAR(120),
    publicado       VARCHAR(60),
    num_propuestas  INT,
    puntaje         INT,
    motivo          TEXT,
    propuesta       TEXT,
    precio_sugerido VARCHAR(120),
    plazo           VARCHAR(60),
    estado          ENUM('nueva','descartada','pendiente','aprobada','ignorada') NOT NULL DEFAULT 'nueva',
    creado          DATETIME NOT NULL,
    actualizado     DATETIME NOT NULL,
    UNIQUE KEY uq_fuente_id (fuente, id_externo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
"""

ESTADOS = ("nueva", "descartada", "pendiente", "aprobada", "ignorada")
CAMPOS_EDITABLES = {"puntaje", "motivo", "propuesta", "precio_sugerido", "plazo", "estado"}


def _ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class BaseDatos:
    def __init__(self, cfg):
        self.tipo = cfg.DB_TIPO
        self._lock = threading.Lock()
        if self.tipo == "mysql":
            import mysql.connector
            self._con = mysql.connector.connect(
                host=cfg.DB_HOST, port=cfg.DB_PUERTO, user=cfg.DB_USUARIO,
                password=cfg.DB_PASSWORD, database=cfg.DB_NOMBRE,
                charset="utf8mb4", autocommit=True)
            self._ph = "%s"
            esquema = ESQUEMA_MYSQL
        else:
            import sqlite3
            self._con = sqlite3.connect(cfg.DB_SQLITE, check_same_thread=False)
            self._con.row_factory = sqlite3.Row
            self._ph = "?"
            esquema = ESQUEMA_SQLITE
        self._ejecutar(esquema)

    def _sql(self, sql):
        return sql.replace("?", self._ph)

    def _ejecutar(self, sql, params=(), traer=False):
        with self._lock:
            if self.tipo == "mysql":
                self._con.ping(reconnect=True)
                cur = self._con.cursor(dictionary=True)
            else:
                cur = self._con.cursor()
            cur.execute(self._sql(sql), params)
            filas = [dict(f) for f in cur.fetchall()] if traer else None
            ultimo = cur.lastrowid
            if self.tipo != "mysql":
                self._con.commit()
            cur.close()
            return filas if traer else ultimo

    def existe(self, fuente, id_externo) -> bool:
        filas = self._ejecutar(
            "SELECT id FROM oportunidad WHERE fuente = ? AND id_externo = ?",
            (fuente, str(id_externo)), traer=True)
        return bool(filas)

    def guardar(self, op: dict) -> int:
        ahora = _ahora()
        return self._ejecutar(
            "INSERT INTO oportunidad (fuente, id_externo, titulo, url, descripcion, presupuesto,"
            " publicado, num_propuestas, estado, creado, actualizado)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'nueva', ?, ?)",
            (op["fuente"], str(op["id_externo"]), op["titulo"][:500], op["url"][:1000],
             op.get("descripcion") or "", (op.get("presupuesto") or "")[:120],
             (op.get("publicado") or "")[:60], op.get("num_propuestas"), ahora, ahora))

    def actualizar(self, id_op: int, **campos):
        desconocidos = set(campos) - CAMPOS_EDITABLES
        if desconocidos:
            raise ValueError(f"Campos no permitidos: {desconocidos}")
        if "estado" in campos and campos["estado"] not in ESTADOS:
            raise ValueError(f"Estado inválido: {campos['estado']}")
        partes = ", ".join(f"{c} = ?" for c in campos)
        valores = list(campos.values()) + [_ahora(), id_op]
        self._ejecutar(f"UPDATE oportunidad SET {partes}, actualizado = ? WHERE id = ?", valores)

    def obtener(self, id_op: int):
        filas = self._ejecutar("SELECT * FROM oportunidad WHERE id = ?", (id_op,), traer=True)
        return filas[0] if filas else None

    def resumen(self) -> dict:
        filas = self._ejecutar(
            "SELECT estado, COUNT(*) AS n FROM oportunidad GROUP BY estado", traer=True)
        return {f["estado"]: f["n"] for f in filas}

    def pendientes(self, limite=10):
        return self._ejecutar(
            "SELECT * FROM oportunidad WHERE estado = 'pendiente' ORDER BY puntaje DESC, id DESC LIMIT ?",
            (limite,), traer=True)
