#!/bin/sh
set -e

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    -- 1. Accounts Service Database & User
    CREATE USER accounts_user WITH PASSWORD 'accounts_pass';
    CREATE DATABASE accounts_db OWNER accounts_user;
    REVOKE ALL ON DATABASE accounts_db FROM PUBLIC;
    GRANT ALL PRIVILEGES ON DATABASE accounts_db TO accounts_user;

    -- 2. Vet Service Database & User
    CREATE USER vet_user WITH PASSWORD 'vet_pass';
    CREATE DATABASE vet_db OWNER vet_user;
    REVOKE ALL ON DATABASE vet_db FROM PUBLIC;
    GRANT ALL PRIVILEGES ON DATABASE vet_db TO vet_user;

    -- 3. Reports Service Database & User
    CREATE USER reports_user WITH PASSWORD 'reports_pass';
    CREATE DATABASE reports_db OWNER reports_user;
    REVOKE ALL ON DATABASE reports_db FROM PUBLIC;
    GRANT ALL PRIVILEGES ON DATABASE reports_db TO reports_user;

    -- 4. Requests Service Database & User
    CREATE USER requests_user WITH PASSWORD 'requests_pass';
    CREATE DATABASE requests_db OWNER requests_user;
    REVOKE ALL ON DATABASE requests_db FROM PUBLIC;
    GRANT ALL PRIVILEGES ON DATABASE requests_db TO requests_user;
EOSQL
