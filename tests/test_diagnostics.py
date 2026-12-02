from __future__ import annotations

import pytest

from hfaf.diagnostics import diagnose, suggestions

ACCIONES = {
    "Añade",
    "Incluye",
    "Enlaza",
    "Retira",
    "Revisa",
    "Conecta",
    "Cierra",
    "Completa",
    "Declara",
    "Ajusta",
    "Unifica",
    "Separa",
    "Mueve",
    "Usa",
}

PATRONES = [
    (
        "fatal error: foo.h: No such file or directory",
        "firmware",
        ("foo.h", "includes", "hfaf.yaml"),
    ),
    (
        "Error: implicit declaration of function 'delay_ms'",
        "firmware",
        ("cabecera", "delay_ms"),
    ),
    (
        "x.cpp: In function 'f': 'foo' was not declared in this scope",
        "firmware",
        ("cabecera",),
    ),
    (
        "main.o: undefined reference to `gpio_init'",
        "firmware",
        ("Enlaza", "gpio_init"),
    ),
    (
        "%Error: NEEDTIMINGOPT: Use --timing to enable timing controls",
        "hdl",
        ("--timing", "retardos"),
    ),
    (
        "%Error: Timing control construct is not supported by Verilator",
        "hdl",
        ("retardos",),
    ),
    (
        "%Error-MULTIDRIVER: Signal 'bus' has multiple drivers",
        "hdl",
        ("conductores",),
    ),
    (
        "ERC: warning: multiple drivers for net n1",
        "hdl",
        ("conductores",),
    ),
    (
        "ERC: Pin not connected: U1 pad 3",
        "pcb",
        ("Conecta", "NC"),
    ),
    (
        "ERC: Input pin not driven: U2 pad 1",
        "pcb",
        ("Conecta",),
    ),
    (
        "DRC: invalid_outline at (10, 20)",
        "pcb",
        ("Edge.Cuts",),
    ),
    (
        "** found 3 unconnected items **",
        "pcb",
        ("conexiones",),
    ),
]


@pytest.mark.parametrize("output,target,esperado", PATRONES)
def test_suggestions_reconoce_cada_patron(
    output: str, target: str, esperado: tuple[str, ...]
) -> None:
    hints = suggestions(output, target)
    assert hints, output
    assert all(hint.split()[0] in ACCIONES for hint in hints)
    assert any(all(palabra in hint for palabra in esperado) for hint in hints)


@pytest.mark.parametrize(
    "output",
    ["", "   \n\t", "todo correcto", "[ok] 0 errors", "compilación completada"],
)
def test_suggestions_devuelve_vacio_sin_coincidencias(output: str) -> None:
    assert suggestions(output, "firmware") == []


@pytest.mark.parametrize(
    "output", [None, 123, True, b"fatal error", ["x"], {"a": 1}, object()]
)
def test_suggestions_nunca_lanza_excepcion(output: object) -> None:
    assert suggestions(output, "firmware") == []  # type: ignore[arg-type]


def test_suggestions_tolera_target_raro() -> None:
    hints = suggestions("fatal error: foo.h: No such file or directory", None)  # type: ignore[arg-type]
    assert hints and any("includes" in hint for hint in hints)


def test_suggestions_sin_duplicados_y_tope_de_cinco() -> None:
    output = "\n".join(
        [
            "fatal error: foo.h: No such file or directory",
            "fatal error: foo.h: No such file or directory",
            "implicit declaration of function 'foo'",
            "undefined reference to `foo'",
            "NEEDTIMINGOPT: Timing control",
            "ERROR: multidriver and multiple drivers",
            "ERC: Pin not connected and unconnected item",
            "DRC: invalid_outline, clearance and silkscreen",
            "latch, width mismatch, conflicting types, syntax error",
        ]
    )
    hints = suggestions(output, "firmware")
    assert 0 < len(hints) <= 5
    assert len(hints) == len(set(hints))


def test_diagnose_mantiene_api_legacy() -> None:
    hints = diagnose("firmware", "fatal error: stdint.h: No such file or directory")
    assert any("stdint.h" in hint for hint in hints)
    assert diagnose("pcb", "** found 1 unconnected item **")
    assert diagnose("firmware", "sin errores")
