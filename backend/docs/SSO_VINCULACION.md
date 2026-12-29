# Vincular a mano una cuenta previa con el SSO

La app liga una cuenta previa a una identidad nueva solo si el proveedor de identidad (IdP) afirma `email_verified: true`,
el email coincide (sin distinguir mayúsculas), hay una única cuenta con ese email y aún no está vinculada.
En los demás casos responde 403 y hace falta este procedimiento.

Authentik devuelve `email_verified: false` por defecto desde la versión 2025.10. No conviene forzarlo a `true` si nadie
verifica esos correos: permitiría apropiarse de una cuenta ajena declarando su email.

1. **Confirma con la persona, por un canal conocido,** que la cuenta de la app es suya.
2. Haz una copia de seguridad de la base de datos.
3. Lista las cuentas sin vincular (desde `backend/`): `.venv/bin/python scripts/link_sso_account.py --listar`
4. Obtén el `sub` de esa persona en el IdP. En Authentik se ve en la vista previa del proveedor OAuth2 de la app,
   eligiendo a esa persona. Debe ser el `sub` de **ese** proveedor: puede variar de uno a otro.
5. Comprueba sin escribir: `.venv/bin/python scripts/link_sso_account.py --usuario NOMBRE --sujeto SUB`
6. Si es correcto, repite añadiendo `--aplicar`.
7. Pide a la persona que entre y comprueba que ve sus datos.

El script rechaza cuentas ya vinculadas o desactivadas y sujetos en uso, y no cambia el rol. Pero **al entrar por SSO el
rol de administración solo se conserva si el IdP envía el grupo indicado en `AUTHENTIK_ADMIN_MATCHES`**: compruébalo antes
de vincular una cuenta de administración.

Si hay varias cuentas con el mismo email (aunque difieran en mayúsculas), decide con la persona cuál es la buena; las
demás no se fusionan.
