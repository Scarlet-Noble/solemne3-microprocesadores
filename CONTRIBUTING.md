# Cómo trabajamos

La rúbrica descuenta hasta **−20 puntos individuales** a quien no tenga commits propios o no explique su parte. Cada integrante hace commits desde **su propia cuenta**.

## Flujo
1. Tomen un issue de su rol (etiquetas `rol:...`) y asígnenselo.
2. Rama por tarea: `rol/descripcion-corta` (p. ej. `firmware/modo-seguro`, `backend/ruta-estado`).
3. Commits pequeños con mensaje claro en español: qué cambia y por qué.
4. Pull request hacia `main` para cambios grandes; otro integrante lo revisa (así todos conocen otras partes: en la defensa cada uno explica su parte **y la de otro**).
5. Las pruebas (`pruebas.yml`) deben pasar antes de unir.

## Secretos (−10 puntos si aparecen, incluido el historial)
- Nada de contraseñas, tokens ni claves en el código ni en commits.
- Local: `.env` (copiado de `.env.example`, ya está en `.gitignore`).
- GitHub Actions: Settings → Secrets and variables → Actions.
- Si un secreto se sube por error: avisen al grupo y **rótenlo** (borrar el commit no basta).

## IA
Se permite usar IA si se declara en el README (sección "Herramientas de IA"). Agreguen la herramienta que usen. Cualquier integrante debe poder explicar cualquier parte del código.

## Software
Solo software libre y planes gratuitos: si un servicio pide tarjeta de crédito, no se usa (−10 puntos).
