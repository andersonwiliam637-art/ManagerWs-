# Fase 14 — facturación ManagerWS mediante Recurrente

## Arquitectura actual en el código

- Backend: Flask en Render.
- Persistencia: PostgreSQL con esquema managerws en Neon.
- Checkout: enlaces alojados de Recurrente para Pro, Business y Enterprise.
- Webhook: POST /webhooks/recurrente.
- La activación del acceso depende de eventos de pago verificados; volver desde la página de checkout no activa por sí solo una suscripción.

## Controles incorporados

- Verificación de firma Svix/Recurrente sobre el cuerpo original del webhook.
- Rechazo de firmas ausentes o inválidas.
- Idempotencia por ID de evento y por transacción del proveedor.
- El evento intent.succeeded valida el plan configurado, el estado de pago, la moneda y el importe esperado antes de activar la suscripción.
- Los eventos de suscripción actualizan estado, gracia y cancelación, pero un evento de creación/actualización sin cobro confirmado no concede acceso.
- Los pagos fallidos pasan a past_due con un período de gracia configurable.
- Los planes se resuelven por organización y el webhook exige que el cliente se vincule a una cuenta activa/verificada.

## Variables de entorno

- RECURRENTE_WEBHOOK_SECRET
- RECURRENTE_PRODUCT_PRO_ID
- RECURRENTE_PRODUCT_BUSINESS_ID
- RECURRENTE_PRODUCT_ENTERPRISE_ID
- BILLING_GRACE_DAYS=3

Guardar el secreto únicamente en Render. No incluirlo en Git ni compartirlo por chat.

## Verificación pendiente

Las pruebas automatizadas del repositorio usan firmas y payloads de prueba. No demuestran por sí solas que el webhook Live de Recurrente esté configurado correctamente, que los IDs de producto coincidan con el panel del proveedor, ni que una transacción real haya activado/cancelado el plan. Realizar esas verificaciones primero en una organización de staging o con una ventana de prueba acordada.
