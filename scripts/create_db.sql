-- Run once as the postgres superuser:  sudo -u postgres psql -f scripts/create_db.sql
CREATE ROLE prospect LOGIN PASSWORD 'prospect';
CREATE DATABASE prospect OWNER prospect;
