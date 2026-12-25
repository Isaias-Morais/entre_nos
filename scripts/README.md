# Scripts Operacionais e de Automação

Este diretório reserva espaço para scripts utilitários do projeto Entre Nós que serão adicionados nas próximas fases:

- `export_openapi.py`: exporta o schema OpenAPI gerado pelo backend FastAPI para consumo e validação de contratos com o frontend (tipagem TypeScript).
- `cleanup_expired.py`: rotina de manutenção para limpeza de registros expirados (ex.: sessões, convites ou dados sujeitos a retenção/LGPD).
- `backup_verify.sh`: script de verificação de integridade e restauração de backups do PostgreSQL em ambiente isolado.

> Nenhum script deve conter credenciais hardcoded. Use sempre variáveis de ambiente (`.env` local ou cofre do provedor de infraestrutura).
