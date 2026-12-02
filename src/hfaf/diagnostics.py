from __future__ import annotations

import re

GENERIC_HINT = (
    "Revisa la salida completa. 'hfaf ask --context-only' permite inspeccionar "
    "el contexto RAG sin llamar al modelo."
)


def diagnose(target: str, text: str) -> list[str]:
    """Convierte errores crudos de toolchain en sugerencias accionables."""
    if not text.strip():
        return []
    low = text.lower()
    hints: list[str] = []

    def add(condition: bool, hint: str) -> None:
        if condition and hint not in hints:
            hints.append(hint)

    if target == "firmware":
        match = re.search(r"fatal error:\s*([^\s:]+):\s*no such file", text, re.I)
        add(
            bool(match),
            f"Falta la cabecera '{match.group(1)}': añade #include o el directorio "
            "a targets.firmware.includes." if match else "",
        )
        add(
            "undeclared" in low,
            "Identificador no declarado: decláralo o incluye la cabecera correcta.",
        )
        add(
            "implicit declaration" in low,
            "Llamada sin prototipo: incluye la cabecera que declara la función.",
        )
        add(
            "undefined reference" in low,
            "Símbolo sin definir: -fsyntax-only no enlaza; define la función o "
            "configura el enlazado con arm-none-eabi-gcc.",
        )
        add(
            bool(re.search(r"expected\s+['\"]?[;)]", text)),
            "Error de sintaxis: revisa ';' y paréntesis en la línea indicada.",
        )
        add(
            "conflicting types" in low,
            "Tipos en conflicto: unifica la declaración y la definición.",
        )
    elif target == "hdl":
        add(
            "needtimingopt" in low or "needdelayopt" in low,
            "El testbench usa retardos: usa 'hfaf sim' con Verilator --timing o "
            "iverilog, no el lint de 'check'.",
        )
        add(
            "latch" in low,
            "Posible latch inadvertido: usa always_ff con reset y asigna todos "
            "los casos en always_comb.",
        )
        add(
            "multidriver" in low or "multiple driver" in low,
            "Señal con varios drivers: deja un solo proceso asignándola.",
        )
        add(
            "width mismatch" in low,
            "Anchos distintos: ajusta los vectores o usa extensión de signo explícita.",
        )
    elif target == "pcb":
        add(
            "unconnected" in low,
            "Pines sin conectar: completa el netlist o marca los pines como NC.",
        )
        add(
            "pin type conflict" in low,
            "Conflicto de tipo de pin: revisa que salidas no alimenten salidas.",
        )
        add(
            "invalid_outline" in low or "invalid outline" in low,
            "Contorno inválido: dibuja un Edge.Cuts cerrado y sin autointersecciones.",
        )
        add(
            "clearance" in low,
            "Distancia de seguridad: separa pistas/pads o ajusta las reglas del proyecto.",
        )
        add(
            "silk" in low or "silkscreen" in low,
            "Serigrafía sobre pads: mueve el texto o reduce su tamaño.",
        )
    elif target == "ghdl":
        add(
            "can't open" in low or "file not found" in low,
            "Archivo no encontrado: revisa targets.ghdl.source_dir y los nombres.",
        )
        add(
            "type mismatch" in low,
            "Tipos VHDL incompatibles: usa conversiones explícitas.",
        )
        add(
            "no declaration" in low or "undeclared" in low,
            "Falta declaración: añade 'use ieee.std_logic_1164.all' o declare la señal.",
        )

    if not hints:
        hints.append(GENERIC_HINT)
    return hints
