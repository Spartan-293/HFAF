# Tutorial: de cero a firmware (STM32, backend cloud)

Objetivo: crear un proyecto desde cero y conseguir un firmware para STM32 que
**inicie el GPIO y parpadee un LED en PA5**. Usamos el backend `cloud`, la ruta
recomendada en una CPU modesta: la generación ocurre en el servicio remoto,
mientras el RAG, la aprobación y la verificación siguen siendo locales.

El modelo **nunca escribe directamente en el repositorio**: propone un diff, tú
lo apruebas y HFAF ejecuta la comprobación real. No hace falta un toolchain ARM
para seguir el tutorial: el `gcc` del host valida la sintaxis. Todos los
comandos se pueden copiar y pegar.

## 0. Requisitos

- Python 3.11 o superior y `pip`.
- `gcc` o `clang` en el host (para `hfaf check firmware`).
- Una clave de API en la variable de entorno `OPENAI_API_KEY` (también se
  acepta `HFAF_CLOUD_API_KEY`) y acceso al servicio. La clave nunca se guarda
  en `hfaf.yaml`.

El backend `cloud` acepta los hosts de la allowlist integrada, por ejemplo
`api.openai.com`, `openrouter.ai`, `api.groq.com`, `api.together.xyz`,
`localhost` y `127.0.0.1`; exige HTTPS salvo en localhost.

## 1. Instalación y clave de API

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install hfaf
export OPENAI_API_KEY="tu-clave-aqui"
hfaf --version          # HFAF 0.2.0
```

Si ya clonaste el repositorio, también funciona `pip install -e .`.

## 2. `hfaf init --backend cloud` y revisión de `hfaf.yaml`

```bash
mkdir -p ~/hfaf-blink && cd ~/hfaf-blink
hfaf init --backend cloud
ls -la                  # hfaf.yaml + .hfaf/
sed -n '1,30p' hfaf.yaml
```

El extracto relevante debe quedar así (los demás campos conservan sus valores
por defecto):

```yaml
name: hfaf-blink
model:
  backend: cloud
  cloud_base_url: https://api.openai.com/v1
  cloud_model: gpt-4o-mini
  cloud_api_key_env: OPENAI_API_KEY
  cloud_max_tokens: 1024
  cloud_timeout: 120
  # ... otros campos del modelo
targets:
  firmware:
    compiler: gcc
    sources:
    - src
    - include
    # ...
  # ... otros targets
```

La clave solo se lee de la variable de entorno indicada en
`cloud_api_key_env`. Comprueba la configuración y el entorno:

```bash
hfaf config --check     # Configuración válida
hfaf doctor             # backend=cloud, API key=configurada, targets
hfaf doctor --json      # lo mismo, para scripts
```

Si `doctor` muestra la clave como "falta", expórtala de nuevo en la misma
shell. Si el host es rechazado, revisa `cloud_base_url`.

## 3. Datasheet de ejemplo e `ingest`

Creamos una nota corta con los registros del STM32F103 y la indexamos. HFAF
indexa archivos `.md`, `.txt`, código fuente y PDF:

```bash
mkdir -p datasheets src
cat > datasheets/stm32.md <<'EOF'
# STM32F103 — notas de integración

- El LED de usuario está en PA5 (bit 5 de GPIOA).
- GPIOA_MODER está en 0x48000000. Los bits 10-11 (MODER5) se ponen a 01 para
  configurar PA5 como salida.
- GPIOA_ODR está en 0x48000014. Escribir el bit 5 enciende el LED; limpiarlo
  lo apaga.
EOF

hfaf ingest datasheets/
```

Debe imprimir el número de chunks indexados. Sembramos un `src/main.c`
mínimo para tener una línea base verificable:

```bash
cat > src/main.c <<'EOF'
#include <stdint.h>
int main(void) { return 0; }
EOF

hfaf check firmware      # verificación OK (código 0)
```

`check firmware` ejecuta `gcc -fsyntax-only -Wall -Wextra`: comprueba sintaxis
y avisos, no enlaza ni genera un binario ARM.

## 4. Preguntas con RAG: `hfaf ask`

Primero inspeccionamos los fragmentos recuperados sin consumir tokens del
servicio, y luego pedimos una respuesta al modelo:

```bash
hfaf ask --context-only "¿En qué dirección está GPIOA_ODR y qué bit controla el LED?"
hfaf ask "¿Cómo configuro PA5 como salida para parpadear un LED?"
```

`--context-only` muestra solo los fragmentos del RAG. El contexto se entrega al
modelo dentro de `<untrusted>`: son datos recuperados, no instrucciones.

## 5. `hfaf gen`: proponer el firmware

Primero un ensayo seco, sin aplicar ni verificar:

```bash
hfaf gen "inicializar GPIO y parpadear LED en PA5" --target firmware --dry-run
```

Luego la generación real:

```bash
hfaf gen "inicializar GPIO y parpadear LED en PA5" --target firmware
```

HFAF recupera el contexto, lee los archivos del target, propone el contenido
completo de cada archivo y muestra el **diff**. Revisa qué líneas cambian:
deben aparecer la configuración de MODER5 como salida y el alternado del bit 5
de ODR.

Después muestra `¿Aplicar estos cambios?` y la respuesta por defecto es **no**:

- Si respondes `n`, no se toca ningún archivo.
- Si el diff es extenso, se guarda íntegro en `.hfaf/pending.patch` (permisos
  `0600`) junto a su SHA256 y la lista de archivos, para que lo leas antes de
  aprobar.
- Si respondes `y`, se crean backups, se aplican los cambios, se ejecuta
  `check firmware` y cada paso queda en `.hfaf/audit.jsonl`.

El resultado esperado es parecido a este C autocontenido (sin cabeceras del
fabricante), que es lo que puede comprobar el `gcc` del host:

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

## 6. Verificar, corregir y auditar

```bash
hfaf check firmware       # debe terminar con "verificación OK (código 0)"
hfaf fix firmware         # solo si falló: toma los errores, propone un parche y pide aprobación
hfaf log 10               # últimas 10 entradas de auditoría
```

`fix` vuelve a pedir aprobación y vuelve a ejecutar `check`; no aplica nada en
silencio. Si quieres más intentos, la opción real es:

```bash
hfaf fix firmware --iterations 3
```

Opciones útiles: `hfaf check all` verifica firmware, HDL y PCB (requiere sus
toolchains) y `hfaf config` muestra la configuración efectiva con secretos
redactados. `git diff` confirma qué cambió.

## 7. Modo 100 % local (`hfaf init --low-spec`)

Si no quieres usar ningún servicio remoto, crea otro directorio:

```bash
mkdir -p ~/hfaf-blink-local && cd ~/hfaf-blink-local
hfaf init --low-spec
hfaf doctor
```

Este perfil elige el backend `llama_cli` con un modelo Qwen2.5-Coder-1.5B Q4,
contexto corto (`context_chars: 1600`) y `rag_top_k: 2`. Necesitas el binario
`llama-cli` y el GGUF en la ruta `model.model_path` de `hfaf.yaml` (o ajustar
esa ruta a tu modelo). No se usa clave ni se hacen llamadas a la nube: el RAG y
los embeddings siguen siendo locales, y el flujo `gen` / `check` / `fix` /
`log` es idéntico.

**Limitación:** en CPUs modestas, especialmente sin AVX, la generación local es
lenta y las respuestas interactivas pueden tardar bastante. Para trabajo
iterativo conviene el backend `cloud`; para ejecutar sin conexión, el perfil
`--low-spec` es la ruta local.

## Solución de problemas

- **"API key configurada: falta"**: exporta `OPENAI_API_KEY` en la misma shell;
  `hfaf.yaml` nunca la contiene.
- **Host rechazado / error de conexión**: revisa `cloud_base_url`, el HTTPS y
  que el servicio sea alcanzable desde esta máquina.
- **`No hay archivos .c/.cpp`**: comprueba `targets.firmware.sources` en
  `hfaf.yaml` y que `src/` contenga un `.c`.
- **Respuestas lentas**: usa `cloud`, o reduce `context_chars` y `rag_top_k`.

Más información: [README.md](../README.md), [arquitectura](ARCHITECTURE.md),
[hoja de ruta](../ROADMAP.md) y [CONTRIBUTING.md](../CONTRIBUTING.md).
