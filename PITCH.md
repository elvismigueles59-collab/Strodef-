# NATALY Vision - Propuesta de Valor y Modelo de Negocio

## 1. El Problema del Mercado

Los sistemas actuales de visión artificial para drones de búsqueda y rescate (SAR) son inaccesibles para la mayoría de los equipos:

* **Precio:** Sensores como EchoGuard cuestan más de $10,000 USD, y sistemas como Teledyne FLIR superan los $25,000 USD.
* **Dependencia:** La mayoría requiere hardware de alto rendimiento (GPUs) y conexión a internet constante, lo cual falla en zonas de desastre.
* **Competencia:** Software como SARUAV cobra hasta 1,800 € al año por provincia, pero requiere que el dron transmita a una laptop en tierra.

## 2. Nuestra Solución (NATALY)

NATALY es un SDK de software (Edge Computing) que se instala en una **Raspberry Pi de $35 USD** acoplada a cualquier dron comercial barato.

* **100% Autónomo:** Procesa todo a bordo, sin necesidad de internet.
* **Inteligencia MAVLink:** No solo detecta, sino que puede ordenar al dron que se detenga y descienda al encontrar un objetivo.
* **Interfaz Web Integrada:** El piloto solo necesita un navegador para ver el dashboard, el HUD en vivo y la telemetría.
* **Seguridad de Vuelo (Fail-safe):** Watchdog de heartbeat que activa automáticamente el modo seguro RTL (Return to Launch) si se pierde la conexión con el Pixhawk, límites duros de altitud y caja negra de auditoría (`audit_log.jsonl`).
* **Visión Optimizada:** Modelo ligero YOLOv8 TFLite con tracker por IoU que eleva el rendimiento efectivo a más del doble (26.06 FPS efectivos), además de slicing en 4 recortes para detección a larga distancia (>12 m) y confirmación temporal para evitar falsos positivos.

## 3. Modelo de Negocio (B2B)

No vendemos hardware, vendemos el "cerebro" (Software como Servicio - SaaS).

* **Cliente Objetivo:** Fabricantes de drones (DJI, Autel, o ensambladores de F450) y Agencias de Rescate.
* **Precio Sugerido:** Licencia anual de **$499 USD por dron**. Es un 90% más barato que la competencia y ofrece más autonomía.
* **Margen:** Al ser software, el costo de replicación es de $0. El margen de ganancia es del 100%.

## 4. Ventaja Competitiva

Mientras que los competidores venden hardware pesado o suscripciones caras, NATALY democratiza la tecnología. Cualquier dron de $500 USD puede volverse un dron de rescate inteligente de $1,000 USD con nuestro software.

## 5. Validación Técnica y Madurez (Estado Actual)

El software ya se encuentra desarrollado, optimizado y validado en entorno Linux equivalente a Raspberry Pi 4 (`aarch64`, 4 vCPU, procesando a 640×360):

* **Rendimiento medido:** 14.36 FPS en inferencia pura normal, 3.62 FPS en modo larga distancia (slicing) y **26.06 FPS efectivos** con Tracker IoU activo (26.21 FPS end-to-end en video).
* **Comunicación MAVLink real:** Validada mediante `mock_pixhawk.py` por UDP (`127.0.0.1:14550`); se ha comprobado el envío de `HOLD`/`DESCEND` con acuse `COMMAND_ACK` y la activación automática de `RTL` tras pérdida de heartbeat.
* **Calidad de software:** 24 pruebas unitarias automáticas de seguridad y configuración en verde, más Integración Continua (CI) en GitHub Actions.
* **Despliegue:** Listo para Docker con `HEALTHCHECK`, usuario no-root y operación 100% offline.


* **Visión Térmica Adaptativa:** Cambio automático RGB ↔ térmica según el nivel de luz (umbrales 55/85 con histéresis), preprocesado CLAHE y falso color (`INFERNO`) para búsqueda nocturna o en edificios derrumbados, sin romper la seguridad MAVLink ni el tracker.

## 6. Próximos Pasos y Búsqueda de Alianzas

Actualmente el SDK funciona en modo simulación lógica, simulación MAVLink real y benchmark en nube. Buscamos colaboradores, universidades, convocatorias o inversionistas semilla interesados en aportar hardware de vuelo (Pixhawk/ArduPilot + Raspberry Pi 4 + cámara) para ejecutar las pruebas finales en banco y vuelo real, y escalar el producto a agencias de rescate.
