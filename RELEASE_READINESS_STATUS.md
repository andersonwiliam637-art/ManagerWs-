# ManagerWS — estado de preparación de release

**Estado: cambios de estabilización en una rama aislada; no desplegados en producción.**

## Infraestructura verificada

- Repositorio GitHub: andersonwiliam637-art/ManagerWs-.
- Rama de producción: main.
- Servicio Render: ManagerWs-, Docker, plan Free, región Ohio.
- Último deploy inspeccionado: commit d38d08a, estado live, finalizado el 30 de noviembre de 2026.
- Base Neon visible: proyecto ManagerWS, base managerws_db, esquema managerws.
- La base contiene la restricción PostgreSQL fk_audit_org_actor sobre audit_log(organization_id, actor_user_id) → membership(organization_id, user_id).

## Hallazgo de registro corregido en la rama

El registro agregaba Membership y AuditLog dentro de una sola transacción sin vaciar explícitamente la membresía antes del evento de auditoría. La base PostgreSQL sí tiene fk_audit_org_actor; la rama ahora ejecuta flush() después de agregar la membresía.

También se cambió el orden de entrega de correo: la transacción de usuario/empresa/membresía/token/auditoría se confirma antes de llamar al proveedor externo. Si el correo falla, la empresa permanece creada y el flujo de reenviar verificación permite recuperarse.

## Mejoras incluidas en la rama

- Prueba de regresión que simula la restricción de auditoría compuesta.
- Pruebas para que un fallo del proveedor de correo no elimine la empresa.
- Módulo determinista de análisis financiero por organización.
- Acceso a análisis desde Pro; segmentación de mora en Business; vencimientos programados a 30/60/90 días en Enterprise.
- CSP con nonce para scripts inline del panel y compatibilidad con el widget de Cloudflare Turnstile.
- Retiro de enlaces y documentación obsoletos de PayPal/Railway/Supabase.

## Pendientes antes de producción

1. Ejecutar la suite completa de CI y corregir cualquier fallo.
2. Verificar /health y /ready en staging.
3. Verificar configuración Render de Resend, Redis, Turnstile y Recurrente; las variables secretas no se inspeccionaron.
4. Ensayar registro, verificación y recuperación de correo con un buzón controlado.
5. Probar aislamiento entre dos organizaciones.
6. Completar la comparación integral del ORM con Neon y crear migraciones Alembic versionadas.
7. Verificar webhook Recurrente con el entorno real antes de declarar activación/cancelación Live certificadas.

La rama de trabajo no está conectada al servicio Render de producción. No se ha modificado la rama main, variables de Render ni datos de Neon.
