# Tutorial: De cero a firmware con HFAF (backend cloud)

Objetivo: crear un proyecto desde cero y llevarlo a un firmware tipo STM32 que
"parpadea un LED" en PA5, usando el backend `cloud`. El modelo propone cambios,
tú los apruebas y HFAF ejecuta la verificación real. **No hace falta tener
instalado un toolchain ARM**: el `gcc` del host valida la sintaxis; el compilador
ARM se configura solo al final, cuando quieras generar hardware real.

Los comandos son reproducibles con el demo incluido en el repositorio
(`demo/`): se usan `demo/src` y `demo/datasheets` como semilla.

---

## 0. Antes de empezar

Necesitas:

- Python 3.11 o superior y `git`.
- `gcc` o `clang` en el host (para `check firmware`).
- Un endpoint HTTP compatible con la API de chat (**alcanzable desde esta
  máquina**) y una clave en una variable de entorno permitida. HFAF solo
  comprueba conectividad y disponibilidad del servicio; la configuración del
  endpoint corre por tu cuenta.
- Conectividad: el backend `cloud` necesita HTTPS (salvo `localhost` / `127.0.0.1`)
  y un host de la allowlist integrada; si el host no está permitido, el CLI lo
  rechaza antes de llamar al servicio.

### ¿Por qué cloud en una CPU lenta?

El backend local `llama_cli` funciona en CPUs sin AVX, pero es lento: en un
Celeron N2820 de 2 núcleos con un modelo de 1,1 B se midieron ~0,3 tokens/s. Para
trabajo interactivo conviene `cloud`: la generación ocurre en el servicio remoto,
mientras el RAG y los embeddings siguen siendo locales (rápidos y sin cargar un
segundo modelo). Todo lo demás —aprobación, sandbox, auditoría— es igual.

## 1. Instalación

```bash
git clone https://github.com/Spartan-293/HFAF.git
cd HFAF
python3 -m venv .venv && source .venv/bin/activate
pip install -e .
hfaf --version          # HFAF 0.1.1
```

También vale `pip install hfaf`. Para desarrollo: `pip install -e '.[dev]'`.

## 2. `hfaf init`: crear el proyecto

```bash
mkdir -p ~/hfaf-blink && cd ~/hfaf-blink
hfaf init
ls -la                  # hfaf.yaml + .hfaf/
```

`hfaf init` detecta CPU, binarios y modelos locales y escribe un `hfaf.yaml`
portátil (rutas con `~` y variables de entorno). No necesita GGUF si vas a usar
`cloud`. Ahora sembramos el proyecto con archivos del demo:

```bash
cp -r /ruta/a/HFAF/demo/src /ruta/a/HFAF/demo/datasheets .
```

## 3. Cambiar a backend cloud y comprobar el entorno

Edita `hfaf.yaml` y deja la sección `model` así (ajusta `cloud_base_url` y
`cloud_model` a un host permitido y a un modelo disponible en tu servicio):

```yaml
name: hfaf-blink
model:
  backend: cloud
  cloud_base_url: https://<host-permitido>/v1
  cloud_model: <modelo-disponible>
  cloud_api_key_env: HFAF_CLOUD_API_KEY
  cloud_max_tokens: 1024
  cloud_timeout: 120
  temperature: 0.1
  embed_path: ""          # vacío => embeddings léxicos locales
targets:
  firmware:
    compiler: gcc
    sources: [src, include]
    includes: [src, include]
chunk_size: 400
chunk_overlap: 60
context_chars: 1600       # presupuesto pequeño: útil en CPU lenta
rag_top_k: 2
```

La clave **nunca** se guarda en `hfaf.yaml`: solo se lee de la variable de entorno
indicada (el otro nombre permitido es el que aparece en la configuración por
defecto). Expórtala en la misma shell donde corras HFAF:

```bash
export HFAF_CLOUD_API_KEY='tu-clave'
hfaf config --check       # Configuración válida
hfaf doctor               # backend=cloud, API key configurada, targets
hfaf doctor --json        # igual, para scripts
```

Si `doctor` muestra la clave como "falta", vuelve a exportarla. Si el host es
rechazado, revisa `cloud_base_url`: debe usar HTTPS y un host de la allowlist.

## 4. Verificación inicial (solo host gcc)

El target firmware recoge `src/` e `include/` y ejecuta
`gcc -fsyntax-only -Wall -Wextra`. Es decir: comprueba sintaxis y avisos, **no
enlaza ni genera un binario ARM**. Por eso el código de ejemplo es C
autocontenido, sin cabeceras del fabricante:

```c
/* src/main.c — semilla del demo */
#include <stdint.h>
#define SENSOR_ADDR 0x48U
static uint8_t last_value = 0U;
uint8_t sensor_read(void) {
    last_value = (uint8_t)(SENSOR_ADDR & 0xFFU);
    return last_value;
}
int main(void) { return (int)sensor_read(); }
```

```bash
hfaf check firmware      # verificación OK (código 0)
```

## 5. RAG: indexar un datasheet

El demo trae `datasheets/sensor.md`. Añadimos una nota mínima para el LED y
indexamos la carpeta:

```bash
cat > datasheets/gpio.md <<'EOF'
# GPIOA — notas de integración
El LED de usuario está en PA5 (bit 5). El registro GPIOA_MODR está en 0x48000000;
el bit 5 debe ponerse a 01 (salida) en MODER5. GPIOA_ODR está en 0x48000014;
escribir el bit 5 enciende el LED y limpiarlo lo apaga.
EOF

hfaf ingest datasheets/
hfaf ask --context-only "¿Qué dirección I2C usa el sensor?"   # sin llamar al modelo
hfaf ask "¿En qué dirección está GPIOA_ODR y qué bit controla el LED?"
```

`--context-only` muestra los fragmentos recuperados sin consumir tokens del
servicio; útil para depurar el RAG en una máquina lenta. Los fragmentos se
entregan al modelo dentro de `<untrusted>`: son datos, no instrucciones.

## 6. `hfaf gen`: proponer el firmware

Primero un ensayo seco, sin aplicar ni verificar:

```bash
hfaf gen "En src/main.c implementa el parpadeo del LED de PA5: alterna el bit 5 de GPIOA_ODR desde SysTick_Handler y añade led_init() que configure MODER5 como salida. C autocontenido, sin cabeceras del fabricante ni libc." \
  --target firmware --dry-run
```

Revisa el diff. Luego genera de verdad:

```bash
hfaf gen "En src/main.c implementa el parpadeo del LED de PA5: alterna el bit 5 de GPIOA_ODR desde SysTick_Handler y añade led_init() que configure MODER5 como salida. C autocontenido, sin cabeceras del fabricante ni libc." \
  --target firmware
```

HFAF mostrará el diff completo y preguntará `¿Aplicar estos cambios?`
(por defecto, **no**). Antes de responder:

- Si el diff es extenso, se guarda íntegro en `.hfaf/pending.patch` (permisos
  `0600`) con su SHA256 y la lista de archivos; puedes leerlo y comparar el hash.
- Al aplicar se crean backups y cada paso se escribe en `.hfaf/audit.jsonl`.
- El modelo nunca escribe directamente en el repositorio: si rechazas, no hay cambios.

Responde `y` para aprobar. El resultado esperado es parecido a:

```c
#include <stdint.h>
#define LED_PIN (1U << 5U)
#define GPIOA_MODER (*(volatile uint32_t *)0x48000000UL)
#define GPIOA_ODR   (*(volatile uint32_t *)0x48000014UL)

void led_init(void) {
    GPIOA_MODER = (GPIOA_MODER & ~(3UL << 10UL)) | (1UL << 10UL);
}
void SysTick_Handler(void) { GPIOA_ODR ^= LED_PIN; }
int main(void) { led_init(); for (;;) {} }
```

## 7. Verificar y corregir

```bash
hfaf check firmware       # gcc -fsyntax-only -Wall -Wextra sobre src/
```

Si falla, los errores del compilador se conservan en el contexto y se pasan a la
siguiente iteración. Para pedir una corrección explícita:

```bash
hfaf fix firmware         # toma los errores, propone parche, pide aprobación, verifica
hfaf fix firmware --iterations 3
```

`fix` vuelve a pedir aprobación y vuelve a ejecutar `check`; no aplica nada en
silencio.

## 8. Verificación final

```bash
hfaf check firmware       # debe terminar con "verificación OK (código 0)"
hfaf check all            # opcional: firmware + HDL + PCB (requiere sus toolchains)
hfaf config               # configuración efectiva, secretos redactados
hfaf log 10               # últimas entradas de auditoría
```

Con `git diff` (o comparando con los archivos del demo) confirmas qué cambió.

## 9. Para hardware real

Instala el toolchain ARM y cambia el target en `hfaf.yaml`:

```yaml
targets:
  firmware:
    compiler: arm-none-eabi-gcc
    sources: [src, include]
    includes: [src, include]
```

```bash
hfaf doctor               # probe: arm-none-eabi-gcc=sí
hfaf check firmware       # ahora usa el compilador ARM (-fsyntax-only)
```

`check` sigue siendo una comprobación de sintaxis: para flashed real necesitas
startup, script de enlace y la información de registros del fabricante (toda ella
puede indexarse con `hfaf ingest`). Si además tienes `qemu-system-arm`, puedes
usar `hfaf sim firmware` donde lo soporte el target. Sin toolchain ARM, quédate
con `gcc`: el flujo de aprobación y verificación es idéntico.

## 10. Reproducibilidad con el demo

| Paso del tutorial | Equivalente usando `demo/` tal cual |
|---|---|
| `hfaf init` + semilla | `cp -r demo /tmp/hfaf-demo && cd /tmp/hfaf-demo` (el demo ya trae `hfaf.yaml`) |
| Backend cloud | Activa las líneas `cloud` comentadas en `demo/hfaf.yaml` y exporta la clave |
| `hfaf ingest datasheets/` | Indexa `demo/datasheets/sensor.md` |
| `hfaf ask` | "¿Qué dirección I2C usa el sensor?" |
| `hfaf gen` | "añade una lectura de CONFIG/VALUE respetando los 10 ms de espera" |
| `hfaf check` / `hfaf fix` | Igual que arriba, sobre `demo/src/main.c` |

## 11. Problemas comunes

- **"API key configurada: falta"**: exporta la variable en la misma shell; `hfaf.yaml` nunca la contiene.
- **Host rechazado / error de conexión**: revisa `cloud_base_url`, el HTTPS y que el servicio esté disponible desde esta máquina; `hfaf doctor --json` muestra el host y el modelo.
- **Muy lento**: baja `context_chars` y `rag_top_k`, o usa `--context-only` para inspeccionar sin llamar al modelo.
- **`No hay archivos .c/.cpp`**: ajusta `targets.firmware.sources` en `hfaf.yaml`.
- **`arm-none-eabi-gcc=no` en `doctor`**: es normal si no instalaste el toolchain; el host `gcc` basta para este tutorial.

Más información: [README.md](../README.md), [arquitectura](ARCHITECTURE.md),
[hoja de ruta](../ROADMAP.md) y [CONTRIBUTING.md](../CONTRIBUTING.md).
