# ManagerWS — revisión de migraciones PostgreSQL

Fecha de actualización: 2026-12-04

## Estado

El servicio de producción está alojado en Render y la base ManagerWS visible en la cuenta conectada es Neon PostgreSQL, base managerws_db, esquema managerws.

La carpeta migrations/ contiene instrucciones, pero no un entorno Alembic operativo con env.py, script.py.mako y revisiones versionadas. Los archivos migrations_phase*.sql son scripts históricos, no una cadena automática verificada.

Una inspección de solo lectura confirmó que el esquema contiene la restricción compuesta fk_audit_org_actor en audit_log, que exige una membresía correspondiente antes de aceptar una acción de auditoría asociada a usuario y organización. No se modificó el esquema ni se ejecutaron migraciones.

## Riesgo

No uses flask db upgrade ni db.create_all() como atajo en producción. Podrían dejar el esquema divergente, crear objetos en el esquema equivocado o alterar la aplicación de forma no revisada.

## Plan requerido

1. Crear una copia aislada de la base Neon y verificar el procedimiento de restauración.
2. Exportar el esquema managerws sin datos sensibles.
3. Comparar modelos SQLAlchemy con columnas, tipos, valores por defecto, índices, secuencias, claves foráneas, restricciones y triggers.
4. Inicializar Alembic en una rama de trabajo con el esquema explícito managerws.
5. Crear una revisión base revisada manualmente sin recrear ni eliminar objetos existentes.
6. Probar upgrade y rollback en staging, documentando cualquier migración de datos.
7. Hacer merge y despliegue solo después de aprobación de CI y aceptación funcional.

## Estado de validación

- Inspección de fk_audit_org_actor: confirmada en Neon por consulta de solo lectura.
- No se ejecutó ninguna migración ni DDL contra Neon.
- No se completó una comparación integral de todos los modelos y objetos de base.
- No se certificó la conexión de ejecución de Render a Neon desde el proceso Flask.
