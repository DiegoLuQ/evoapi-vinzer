#!/usr/bin/env python3
"""
Script de Inicialización y Configuración Automática de Base de Datos para EvoAPI Gateway
Crea las bases de datos en PostgreSQL (saas_crm y evolution_api),
crea las tablas, índices, clientes iniciales y el usuario administrador (contraseña inicial: ADMIN_INITIAL_PASSWORD del .env).
"""

import os
import sys
from urllib.parse import urlparse
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv(override=True)

try:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
except ImportError:
    print("[ERROR] psycopg2 no está instalado. Ejecute: pip install psycopg2-binary")
    sys.exit(1)

def main():
    print("=" * 65)
    print("   EvoAPI Gateway - Inicializador de Base de Datos PostgreSQL")
    print("=" * 65)

    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        print("[ERROR] DATABASE_URL no está definida en el archivo .env")
        sys.exit(1)

    parsed = urlparse(db_url)
    user = parsed.username or os.getenv("POSTGRES_USER", "postgres")
    password = parsed.password or os.getenv("POSTGRES_PASSWORD", "")
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 5432
    target_crm_db = parsed.path.lstrip("/") or "saas_crm"
    target_evo_db = os.getenv("POSTGRES_EVO_DB", "evolution_api")

    print(f"\n[1/3] Conectando al servidor PostgreSQL en {host}:{port} con usuario '{user}'...")

    # 1. Conectar a la base 'postgres' del sistema para crear las bases de datos si no existen
    admin_dsn = f"postgresql://{user}:{password}@{host}:{port}/postgres"
    try:
        admin_conn = psycopg2.connect(admin_dsn)
        admin_conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = admin_conn.cursor()
        print("  ✓ Conexión establecida con el motor PostgreSQL.")
    except Exception as e:
        print(f"  ✗ Error al conectar con PostgreSQL: {e}")
        print("    Asegúrate de que el contenedor o servicio PostgreSQL esté corriendo.")
        sys.exit(1)

    # 2. Crear las bases de datos si no existen
    databases_to_ensure = [target_crm_db, target_evo_db]
    for db_name in databases_to_ensure:
        if not db_name:
            continue
        try:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if cur.fetchone():
                print(f"  ✓ Base de datos '{db_name}' ya existe.")
            else:
                cur.execute(f'CREATE DATABASE "{db_name}" OWNER "{user}"')
                print(f"  ✓ Base de datos '{db_name}' creada exitosamente.")
        except Exception as e:
            print(f"  ! Aviso al verificar/crear '{db_name}': {e}")

    cur.close()
    admin_conn.close()

    # 3. Inicializar esquemas, tablas, índices y semillas mediante database.py
    print(f"\n[2/3] Creando tablas, esquemas e índices en '{target_crm_db}'...")
    try:
        from database import init_db, get_db
        init_db()
        print("  ✓ Tablas e índices creados y verificados.")
    except Exception as e:
        print(f"  ✗ Error al inicializar esquemas en database.py: {e}")
        sys.exit(1)

    # 4. Verificar usuario administrador
    print("\n[3/3] Verificando usuario administrador predeterminado...")
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT role FROM dashboard_users WHERE username = ?", ("admin",))
        row = cur.fetchone()
        conn.close()
        if row:
            print(f"  ✓ Usuario administrador 'admin' disponible (rol: {row['role']}).")
        else:
            print("  ! Advertencia: no existe el usuario admin.")
    except Exception as e:
        print(f"  ! Error al verificar usuario admin: {e}")

    print("\n" + "=" * 65)
    print("   ¡Configuración de Base de Datos Completada Exitosamente!")
    print("   Ya puedes iniciar EvoAPI con: python main.py o start.bat")
    print("=" * 65 + "\n")

if __name__ == "__main__":
    main()
