-- init.sql — Script de inicialización de CogniBot PostgreSQL
-- Se ejecuta automáticamente cuando se crea el contenedor por primera vez

-- Crear extensiones útiles si están disponibles
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- La creación de tablas la maneja SQLAlchemy al arrancar el backend.
-- Este archivo existe para configurar extensiones o datos iniciales del sistema.
