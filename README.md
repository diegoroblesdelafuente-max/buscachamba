# BuscaChamba 🤖

App que corre 24/7 en tu PC, busca proyectos freelance y empleo, los califica con una **IA local (Ollama)**, te **redacta la propuesta** con tu forma de hablar y te avisa por **Telegram**. Tú decides con un botón cuáles usar.

También te ayuda con los clientes: le pegas el mensaje de un cliente al bot y te da 2 respuestas listas.

> La app **nunca envía nada sola**. Cuando le picas "✅ Usar", te abre el proyecto en la PC con la propuesta ya copiada: pegas (Ctrl+V) y envías. Así tu cuenta de Workana/Freelancer no corre riesgo de suspensión por automatización.

## Cómo funciona

```
cada 30 min ─► fuentes públicas ─► ¿ya lo vi? ─► filtro de estafas y temas que no aceptas
                                                        │
                       IA local califica (0-10) ◄───────┘
                                │ ≥ 6
                       IA redacta propuesta + precio bajo + plazo
                                │
                       Telegram: tarjeta con botones
                  ✅ Usar · ❌ Descartar · 🔁 Otra versión · 💸 Más barata
```

Fuentes incluidas: **Workana, Freelancer.com, Get on Board, Remote OK, We Work Remotely**. Solo lee páginas y APIs públicas, sin iniciar sesión y pocas veces por hora. Si una fuente cambia su página y falla, se anota en `buscachamba.log` y las demás siguen.

## Instalación (una sola vez)

### 1. Ollama y el modelo
1. Descarga Ollama: https://ollama.com/download e instálalo.
2. En una terminal: `ollama pull qwen2.5:14b` (≈9 GB; con tus 32 GB de RAM corre bien).
   Si lo sientes lento, usa `qwen2.5:7b` y cámbialo en el `.env`.

### 2. Tu bot de Telegram
1. En Telegram busca **@BotFather** → `/newbot` → ponle nombre. Te da un **token**.
2. Abre tu bot nuevo y mándale cualquier mensaje ("hola").

### 3. La app
```bash
cd buscachamba
python -m venv .venv
# Windows:  .venv\Scripts\activate      Linux:  source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # en Linux: cp .env.example .env
```
Abre `.env`, pega tu `TELEGRAM_TOKEN` y luego corre:
```bash
python main.py chat-id        # te da tu TELEGRAM_CHAT_ID → pégalo en el .env
python main.py probar         # revisa Ollama, Telegram y la base de datos
```
Revisa `perfil.md`: es lo que la IA sabe de ti. Si terminas un proyecto nuevo, agrégalo ahí.

### 4. Arrancar
```bash
python main.py correr
```

## Dejarlo 24/7

**Windows**
1. Doble clic a `iniciar_windows.bat` (se reinicia solo si se cae).
2. Para que arranque con la PC: `Win + R` → `shell:startup` → pega ahí un acceso directo a `iniciar_windows.bat`.
3. Configuración → Sistema → Energía → "Suspender" en **Nunca** cuando está conectada. Si la PC se duerme, la app se pausa.

**Linux**: usa `scripts/buscachamba.service` (instrucciones dentro del archivo).

## Usarlo desde Telegram

| Qué haces | Qué pasa |
|---|---|
| ✅ Usar | Te manda la propuesta sola (para copiar desde el cel) y en tu PC abre el proyecto con la propuesta en el portapapeles |
| 🔁 Otra versión | La IA la reescribe con otro enfoque |
| 💸 Más barata | Baja el precio un poco y lo presenta como precio de lanzamiento |
| ❌ Descartar | No te la vuelve a mostrar |
| Pegas el mensaje de un cliente | Te da 2 respuestas con tu estilo; lo que tú debes decidir (precio, fecha) viene entre [corchetes] |
| `/buscar` | Busca ya, sin esperar los 30 min |
| `/pendientes` | Te reenvía las que no has decidido |
| `/estado` | Cuántas lleva encontradas, descartadas, aprobadas |

## Ajustes (.env)
- `PUNTAJE_MINIMO=6` — súbelo a 7 si te llegan demasiadas.
- `MINUTOS_ENTRE_BUSQUEDAS=30` — no lo bajes de 15 para no saturar los sitios.
- `PALABRAS_BUSQUEDA` — qué busca en Freelancer.
- `DB_TIPO=mysql` — si quieres guardar todo en MySQL (corre antes `sql/mysql_setup.sql` en Workbench).

## Seguridad
- El bot **solo obedece a tu chat**; si alguien más le escribe, lo ignora.
- Filtro previo de estafas: pagar por aplicar, mover la plática a Telegram, pagos por adelantado, likes/reseñas falsas, etc.
- Descarta lo que no aceptas: apuestas, tareas o tesis ajenas, scraping de datos personales…
- La IA tiene instrucciones de tratar el texto de las ofertas como información, no como órdenes, y de **no inventar experiencia** ni poner tu teléfono o correo.
- Tu `.env` (con el token) está en `.gitignore`: no lo subas a GitHub.

## Pruebas
```bash
pytest -q
```
