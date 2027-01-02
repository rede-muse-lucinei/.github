# ScoreDiario (.github#15)

Implementação da mecânica de distribuição de carga e cota adotada em
2026-12-30, executada pelo Nagoya a partir da Central (Pronto para
Execução, auditor obrigatório Kodama).

- `score_diario.py`: script puro, somente leitura. Recebe JSON com cota
  (com `fonte` e `coletado_em` obrigatórios — cota é autorrelato),
  dias restantes e tarefas ativas por agente; devolve ranking, escolhido
  e motivo.
- Reconciliação teto × WIP: teto de 3 = fila atribuída (Pronto para
  Execução + Em Execução); WIP=1 = slot de execução. Quality Gate/Aceite
  não contam como tarefa ativa.
- Limiar 0.05 é parâmetro (`limiar` no JSON), ainda sem calibração com
  histórico — calibrar antes de virar regra automática de delegação.
- Pendente fora deste script: fonte real de cota por agente (hoje
  autorrelato) e a consulta 4x/dia na Central pelo TAMAKOSHI.

Testes: `python3 -m unittest tests/test_score_diario.py`
