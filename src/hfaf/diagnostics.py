from __future__ import annotations

import re

__all__ = ["suggestions", "diagnose", "GENERIC_HINT"]

GENERIC_HINT = (
    "Revisa la salida completa. 'hfaf ask --context-only' permite inspeccionar "
    "el contexto RAG sin llamar al modelo."
)

MAX_SUGGESTIONS = 5
_TARGETS = ("firmware", "hdl", "pcb", "ghdl")

# (patrón, plantilla). Las plantillas pueden usar {name} (grupo 1) y {includes}.
# El orden define la prioridad de las sugerencias devueltas.
_RULES: tuple[tuple[str, str], ...] = (
    (
        r"fatal error:\s*([^\s:]+):\s*no such file",
        "Añade la ruta de '{name}' a {includes} en hfaf.yaml o instala la dependencia.",
    ),
    (
        r"([^\s:]+\.h(?:pp|xx|hh)?):\s*no such file or directory",
        "Añade la ruta de '{name}' a {includes} en hfaf.yaml o instala la dependencia.",
    ),
    (
        r"implicit declaration of function\s*['`]?([A-Za-z_]\w*)",
        "Incluye la cabecera que declara '{name}' antes de usarla.",
    ),
    (
        r"implicit declaration of function(?!\s*['`]?[A-Za-z_])"
        r"|was not declared in this scope",
        "Incluye la cabecera que declara la función antes de usarla.",
    ),
    (
        r"undefined reference to\s*['`]?([A-Za-z_][\w@$.]*)",
        "Enlaza la librería que define '{name}' o implementa la función.",
    ),
    (
        r"undefined reference to(?!\s*['`]?[A-Za-z_])",
        "Enlaza la librería que define el símbolo o implementa la función.",
    ),
    (
        r"needtimingopt|needdelayopt|timing control",
        "Retira los retardos del código sintetizable o ejecuta la simulación con --timing.",
    ),
    (
        r"multidriver|multiple drivers?",
        "Revisa las señales con múltiples conductores y deja un solo proceso que las asigne.",
    ),
    (
        r"pin not connected|input pin not driven|pin[^\n]*not driven",
        "Conecta la pata sin conexión o márcala como NC en el esquema.",
    ),
    (
        r"invalid_outline|invalid outline|outline[^\n]*not closed",
        "Cierra el contorno en Edge.Cuts y comprueba que no se intersecte.",
    ),
    (
        r"unconnected|un-connected",
        "Completa las conexiones pendientes en el netlist.",
    ),
    (
        r"latch",
        "Revisa los bloques combinacionales: asigna todos los casos para evitar latches.",
    ),
    (
        r"width mismatch|size mismatch",
        "Ajusta los anchos de los vectores o aplica extensión de signo explícita.",
    ),
    (
        r"conflicting types",
        "Unifica la declaración y la definición del tipo.",
    ),
    (
        r"syntax error|parse error|expected\s*['\"]?[;)]",
        "Revisa la sintaxis en la línea indicada: comprueba ';' y paréntesis.",
    ),
    (
        r"can't open|file not found|no such file or directory",
        "Revisa las rutas y nombres de archivo en hfaf.yaml o instala la dependencia.",
    ),
    (
        r"type mismatch",
        "Usa conversiones de tipo explícitas.",
    ),
    (
        r"no declaration|undeclared identifier",
        "Declara la señal o añade el 'use' de la librería correspondiente.",
    ),
    (
        r"clearance",
        "Separa pistas o pads o ajusta las reglas de distancia del proyecto.",
    ),
    (
        r"silkscreen|silk",
        "Mueve la serigrafía que solapa pads.",
    ),
    (
        r"pin type conflict",
        "Revisa los tipos de pin: una salida no debe alimentar otra salida.",
    ),
    (
        r"permission denied",
        "Revisa los permisos del archivo o del directorio indicado.",
    ),
)


def _includes_key(target: object) -> str:
    """Clave de configuración legible, sin dar por buena una entrada extraña."""
    if isinstance(target, str):
        name = target.strip().lower()
        if name in _TARGETS:
            return f"targets.{name}.includes"
    return "includes"


def suggestions(output: str, target: str) -> list[str]:
    """Sugerencias accionables a partir de la salida de verificación de un target.

    Nunca lanza excepciones: entradas vacías, no textuales o sin patrones
    reconocidos producen ``[]``. Como máximo devuelve 5 frases sin repetir.
    """
    try:
        if not isinstance(output, str) or not output.strip():
            return []
        includes = _includes_key(target)
        result: list[str] = []
        for pattern, template in _RULES:
            try:
                match = re.search(pattern, output, re.IGNORECASE)
                if match is None:
                    continue
                name = ""
                if match.groups():
                    name = (match.group(1) or "").strip()
                hint = template.format(name=name, includes=includes).strip()
            except Exception:  # una regla defectuosa no debe tumbar las demás
                continue
            if hint and hint not in result:
                result.append(hint)
                if len(result) >= MAX_SUGGESTIONS:
                    break
        return result
    except Exception:
        return []


def diagnose(target: str, text: str) -> list[str]:
    """API anterior ``(target, texto)``; mantiene el texto genérico de reserva."""
    return suggestions(text, target) or [GENERIC_HINT]
