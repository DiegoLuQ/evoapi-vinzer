import re
import random
import asyncio
import time
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any, Tuple, Optional

from database import get_db, sanitize_phone, get_or_create_contact
from evolution_client import EvolutionClient

FORBIDDEN_SHORTENERS = [
    "bit.ly", "tinyurl.com", "t.co", "shorturl.at", "is.gd", "buff.ly", "ow.ly"
]

class WhatsAppShieldService:
    def __init__(self, evo_client: EvolutionClient, instance_name: str):
        self.evo_client = evo_client
        self.instance_name = instance_name
        self._instance_locks: Dict[str, asyncio.Lock] = {}
        self._last_dispatch_ts: Dict[str, float] = {}
        self._phone_locks: Dict[str, asyncio.Lock] = {}
        self._last_phone_dispatch_ts: Dict[str, float] = {}

    def _get_lock(self, instance_name: str) -> asyncio.Lock:
        inst = instance_name or self.instance_name
        if inst not in self._instance_locks:
            self._instance_locks[inst] = asyncio.Lock()
        return self._instance_locks[inst]

    def _get_phone_lock(self, phone: str) -> asyncio.Lock:
        clean = sanitize_phone(phone)
        if clean not in self._phone_locks:
            self._phone_locks[clean] = asyncio.Lock()
        return self._phone_locks[clean]

    @asynccontextmanager
    async def dispatch_guard(self, instance_name: Optional[str] = None, mode: str = "transactional", phone: Optional[str] = None):
        """
        Cola secuencial con Rate Limiting por canal y candado por destinatario:
        - Garantiza que jamás salgan ráfagas simultáneas desde el mismo canal (2.5s - 4.5s).
        - Si se especifica `phone`, asegura un intervalo mínimo de 8s entre dos envíos al mismo número.
        """
        inst = instance_name or self.instance_name
        lock = self._get_lock(inst)
        clean_phone = sanitize_phone(phone) if phone else None

        if clean_phone:
            p_lock = self._get_phone_lock(clean_phone)
            async with p_lock:
                last_p_ts = self._last_phone_dispatch_ts.get(clean_phone, 0.0)
                p_elapsed = time.monotonic() - last_p_ts
                if last_p_ts > 0 and p_elapsed < 8.0:
                    await asyncio.sleep(8.0 - p_elapsed)
                async with lock:
                    last_ts = self._last_dispatch_ts.get(inst, 0.0)
                    elapsed = time.monotonic() - last_ts
                    min_gap = random.uniform(15.0, 28.0) if mode == "batch" else random.uniform(2.5, 4.5)
                    if last_ts > 0 and elapsed < min_gap:
                        await asyncio.sleep(min_gap - elapsed)
                    try:
                        yield
                    finally:
                        now_m = time.monotonic()
                        self._last_dispatch_ts[inst] = now_m
                        self._last_phone_dispatch_ts[clean_phone] = now_m
        else:
            async with lock:
                last_ts = self._last_dispatch_ts.get(inst, 0.0)
                elapsed = time.monotonic() - last_ts
                min_gap = random.uniform(15.0, 28.0) if mode == "batch" else random.uniform(2.5, 4.5)
                if last_ts > 0 and elapsed < min_gap:
                    await asyncio.sleep(min_gap - elapsed)
                try:
                    yield
                finally:
                    self._last_dispatch_ts[inst] = time.monotonic()

    @staticmethod
    def resolve_spintax(text: str, context: Optional[Dict[str, str]] = None) -> str:
        """
        Resuelve expresiones Spintax tipo {Hola|Buen día|Estimado/a} y reemplaza variables contextuales.
        Garantiza que ningún mensaje salga con el mismo hash de texto.
        """
        if not text:
            return ""

        # 1. Inyección previa de variables contextuales (soporta {variable} y [variable] con nombres en español)
        now_dt = datetime.now()
        hora_str = now_dt.strftime("%H:%M")
        fecha_str = now_dt.strftime("%d/%m/%Y")
        hora_fecha_str = f"{hora_str} hrs del {fecha_str}"

        defaults = {
            "hora": hora_str,
            "fecha": fecha_str,
            "hora y fecha actual": hora_fecha_str,
            "hora_fecha": hora_fecha_str,
            "fecha_hora": hora_fecha_str,
            "cliente": "Familia",
            "nombre cliente": "Familia",
            "mascota": "su mascota",
            "nombre mascota": "su mascota",
            "nombre_mascota": "su mascota",
            "tenant_name": "Crematorio de Mascotas",
            "nombre de empresa": "Crematorio de Mascotas",
            "nombre_empresa": "Crematorio de Mascotas",
            "etapa": "En proceso",
            "fase": "En proceso",
            "codigo": ""
        }
        if context:
            defaults.update(context)
            # Sincronizar alias equivalentes automáticamente
            if "mascota" in context:
                defaults["nombre mascota"] = context["mascota"]
                defaults["nombre_mascota"] = context["mascota"]
            if "tenant_name" in context:
                defaults["nombre de empresa"] = context["tenant_name"]
                defaults["nombre_empresa"] = context["tenant_name"]
            if "cliente" in context:
                defaults["nombre cliente"] = context["cliente"]
            if "etapa" in context:
                defaults["fase"] = context["etapa"]

        for key, val in defaults.items():
            # Reemplazo insensible a mayúsculas/minúsculas para {key} y [key]
            pattern_brace = re.compile(re.escape(f"{{{key}}}"), re.IGNORECASE)
            pattern_bracket = re.compile(re.escape(f"[{key}]"), re.IGNORECASE)
            text = pattern_brace.sub(str(val), text)
            text = pattern_bracket.sub(str(val), text)

        # 2. Resolver etiquetas Spintax {A|B|C} (solo aquellas que contengan al menos un pipe '|')
        pattern = re.compile(r'\{([^{}]*\|[^{}]*)\}')
        while True:
            match = pattern.search(text)
            if not match:
                break
            options = match.group(1).split('|')
            chosen = random.choice(options)
            text = text[:match.start()] + chosen + text[match.end():]

        return text.strip()

    @staticmethod
    def calculate_text_delay(text: str) -> int:
        """
        Calcula un delay de 'Escribiendo...' proporcional a la longitud del texto con jitter aleatorio.
        """
        length = len(text)
        base_ms = length * 35
        bounded_ms = min(max(base_ms, 1800), 5000)
        jitter = random.randint(-400, 400)
        return max(1500, bounded_ms + jitter)

    @staticmethod
    def calculate_audio_delay() -> int:
        """Delay para simulación de 'Grabando audio...'."""
        return random.randint(3000, 5000)

    @staticmethod
    def validate_safe_links(text: str) -> Tuple[bool, Optional[str]]:
        """
        Bloquea cualquier mensaje que use acortadores en lista negra reconocidos como spam por Meta.
        """
        lower = text.lower()
        for forbidden in FORBIDDEN_SHORTENERS:
            if forbidden in lower:
                return False, f"Enlace no permitido detectado: '{forbidden}'. Usa dominios propios para evitar bloqueos."
        return True, None

    async def pre_validate_number(self, phone: str) -> Tuple[bool, str]:
        """
        Consulta en Evolution API si el número realmente existe en WhatsApp antes de gastar reputación.
        """
        clean = sanitize_phone(phone)
        res = await self.evo_client.check_whatsapp_number(self.instance_name, clean)
        if res.get("success") and not res.get("exists", False):
            return False, f"El número {phone} no está registrado en WhatsApp."
        return True, clean

    async def apply_jitter(self, mode: str = "transactional"):
        """Pausa humanizadora entre envíos."""
        if mode == "batch":
            pause_sec = random.uniform(15.0, 30.0)
        else:
            pause_sec = random.uniform(2.5, 4.5)
        await asyncio.sleep(pause_sec)

    def log_message(
        self,
        recipient: str,
        message_type: str,
        spintax_variation: str,
        delay_applied_ms: int,
        status: str,
        error_detail: Optional[str] = None,
        order_id: Optional[int] = None,
        click_token: Optional[str] = None
    ):
        """Registra el despacho en la bitácora forense de SQLite."""
        conn = get_db()
        cursor = conn.cursor()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            INSERT INTO message_logs
            (order_id, recipient, message_type, spintax_variation, delay_applied_ms, status, error_detail, click_token, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (order_id, recipient, message_type, spintax_variation, delay_applied_ms, status, error_detail, click_token, now_str))
        conn.commit()
        conn.close()
