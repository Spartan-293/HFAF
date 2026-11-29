# Sensor XYZ — notas de integración

El sensor XYZ se comunica por I2C con dirección 0x48 en modo de 7 bits.

- El registro `CONFIG` está en la dirección 0x00.
- El bit 0 de `CONFIG` habilita el modo de lectura continua.
- El registro `VALUE` está en 0x01 y contiene el último valor medido.
- Tras escribir `CONFIG`, hay que esperar 10 ms antes de leer `VALUE`.

Ejemplo de secuencia: escribir 0x01 en CONFIG, esperar, leer VALUE.
