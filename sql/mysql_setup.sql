-- Solo si quieres usar MySQL en lugar de SQLite. Córrelo en MySQL Workbench como root.
-- La tabla la crea la app sola al arrancar.
CREATE DATABASE IF NOT EXISTS buscachamba CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'buscachamba'@'localhost' IDENTIFIED BY 'CambiaEstaClave';
GRANT SELECT, INSERT, UPDATE, CREATE ON buscachamba.* TO 'buscachamba'@'localhost';
FLUSH PRIVILEGES;

-- Consultas útiles para tu portafolio / seguimiento:
-- SELECT fuente, estado, COUNT(*) FROM buscachamba.oportunidad GROUP BY fuente, estado;
-- SELECT titulo, puntaje, url FROM buscachamba.oportunidad WHERE estado='aprobada' ORDER BY actualizado DESC;
