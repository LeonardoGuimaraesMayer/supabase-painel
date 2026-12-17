# Supabase Painel

Janela pequena para Windows, sempre por cima das outras, que mostra o uso de cada projeto Supabase comparado com o limite do plano Free:

- Banco: 500 MB
- Storage: 1 GB
- Usuários ativos por mês: 50.000

Ela se atualiza a cada 5 minutos. Aperte **F5** para atualizar na hora.

## Como usar

1. Instale o Python 3.10 ou mais novo. Não precisa de nenhuma biblioteca extra.
2. Crie um Personal Access Token em https://supabase.com/dashboard/account/tokens
3. Rode `python painel.py` ou dê dois cliques em `painel.bat`.
4. Na primeira vez, cole o token. Ele fica salvo só no seu PC, em `%APPDATA%\supabase-painel\config.json`.

Você também pode passar o token pela variável de ambiente `SUPABASE_ACCESS_TOKEN`. Para trocar de conta, apague o `config.json`.

## Limitações

- Egress, Edge Functions e Realtime não aparecem: a API do Supabase não libera esses números para tokens pessoais. O painel mostra o link da página Usage.
- O painel avisa (título com ⚠, rodapé vermelho e um bip) quando qualquer item passa de 80%.
- Projetos pausados aparecem sem números.

## Licença

MIT © 2026 Leonardo Guimarães Mayer. Veja [LICENSE](LICENSE).
