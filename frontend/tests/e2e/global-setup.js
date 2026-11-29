// Migra la BD de desarrollo y prepara los usuarios "e2e" (Vendedor) y "e2e-admin" (Administrador)
// con una contraseña aleatoria por corrida
import { execFileSync } from 'node:child_process';
import { randomBytes } from 'node:crypto';

const SEED = `
import os
from app.core.clock import utcnow
from app.core.db import SessionLocal
from app.modules.auth import service as auth
from app.modules.users import service as users
from app.modules.users.models import Role

password = os.environ["E2E_PASSWORD"]
with SessionLocal() as session:
    for username, full_name, role in [
        ("e2e", "Prueba E2E", Role.SELLER),
        ("e2e-admin", "Admin E2E", Role.ADMIN),
    ]:
        if users.get_by_username(session, username) is None:
            users.create_user(session, username=username, full_name=full_name, password=password, role=role)
        else:
            auth.reset_password(session, username, password, utcnow())
`;

export default function globalSetup() {
  process.env.E2E_PASSWORD = randomBytes(18).toString('base64url');
  const backend = ['run', '--directory', '../backend'];
  execFileSync('uv', [...backend, 'alembic', 'upgrade', 'head'], { stdio: 'inherit' });
  execFileSync('uv', [...backend, 'python', '-c', SEED], { stdio: 'inherit', env: process.env });
}
