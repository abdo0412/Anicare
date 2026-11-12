# Accounts Service API (`services/accounts`)

Consul service name: `accounts`  
Database: `accounts_db` (`accounts_user`)

## Token format

Signed token (`Authorization: Bearer <token>`) with fields:
- `user_id`
- `username`
- `role`: `administrator` | `veterinarian` | `farmer`
- `clinic_id`
- `status`: `invited` | `pending` | `active` | `suspended`

## Endpoints

- `GET /health`: health check for Consul.
- `POST /register`: register a veterinarian or farmer account (`status="pending"`).
- `POST /invite`: veterinarian or admin creates an invited farmer account (`status="invited"`).
- `POST /login`: authenticate an `active` account and return a signed token.
- `GET /verify`: validate a Bearer token and return current account status.
- `GET /accounts` & `PATCH /accounts/<user_id>/status`: list accounts and update status (`invited`, `pending`, `active`, `suspended`).
